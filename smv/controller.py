"""앱의 상태. 창들은 이 상태를 보고 그리기만 한다."""
import copy

from pynput import keyboard
from PyQt6.QtCore import QAbstractNativeEventFilter, QCoreApplication, QFile, QObject, QTimer, pyqtSignal

from . import keys, winapi
from .store import is_valid_name

HOTKEY_IDS = {"hotkey_overlay": 1, "hotkey_add": 2}
NAVIGATION = {"tab", "space", "enter"}


class KeyReader(QObject):
    """키 입력을 듣는다. 콜백은 신호만 보내고 바로 돌아온다."""
    pressed = pyqtSignal(str, object)
    released = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.listener = None

    def start(self):
        if self.listener is None:
            self.listener = keyboard.Listener(
                on_press=lambda k: self.pressed.emit(keys.event_name(k), keys.event_vk(k)),
                on_release=lambda k: self.released.emit(keys.event_name(k)))
            self.listener.daemon = True
            self.listener.start()

    def stop(self):
        if self.listener is not None:
            self.listener.stop()
            self.listener = None


class HotkeyFilter(QAbstractNativeEventFilter):
    def __init__(self, callback):
        super().__init__()
        self.callback = callback

    def nativeEventFilter(self, event_type, message):
        if winapi.IS_WINDOWS and bytes(event_type).startswith(b"windows"):
            hotkey_id = winapi.hotkey_from_message(message)
            if hotkey_id is not None:
                QTimer.singleShot(0, lambda: self.callback(hotkey_id))
                return True, 0
        return False, 0


class Controller(QObject):
    keys_changed = pyqtSignal()       # 누른 키나 화면에서 고른 조합키
    profile_changed = pyqtSignal()    # 열려 있는 프로필이나 그 내용
    profiles_changed = pyqtSignal()   # 프로필 목록
    settings_changed = pyqtSignal()
    status_changed = pyqtSignal()
    message = pyqtSignal(str, bool)   # 알림 문구, 되돌릴 수 있는지
    error = pyqtSignal(str, str)      # 문구 이름, 자세한 내용
    overlay_requested = pyqtSignal()
    add_requested = pyqtSignal()
    hold_changed = pyqtSignal(bool)

    def __init__(self, store, parent=None):
        super().__init__(parent)
        self.store = store
        self.settings = store.settings
        self.profile = None
        self.data = {"metadata": {"apps": [], "detect_keys": True}, "shortcuts": {}}
        self.pressed = {}            # 이름: 가상 키 코드
        self.virtual = set()         # 화면에서 클릭해 둔 조합키
        self.last_combo = ""
        self.paused = False
        self.app = ""                # 마지막으로 쓴 다른 앱
        self.app_linked = False
        self.app_elevated = False
        self.capture = None          # 단축키를 입력받는 칸
        self.own_window_active = lambda: False
        self.typing_here = lambda: False
        self.failed_hotkeys = set()
        self._undo = []              # (프로필, 바뀐 메모의 이전 값, 통째로 되돌릴 내용)
        self._app_map = {}
        self._holding = False
        self.unreadable = set()      # 읽지 못한 프로필. 앱을 바꿀 때마다 다시 알리지 않는다.

        self.reader = KeyReader(self)
        self.reader.pressed.connect(self.on_press)
        self.reader.released.connect(self.on_release)
        self._filter = HotkeyFilter(self.on_hotkey)

        self._app_timer = QTimer(self, interval=300)
        self._app_timer.timeout.connect(self.check_app)
        self._stuck_timer = QTimer(self, interval=150)
        self._stuck_timer.timeout.connect(self.drop_stuck_keys)
        self._hold_timer = QTimer(self, singleShot=True)
        self._hold_timer.timeout.connect(self._start_hold)

        self._app_map = self.store.app_map()
        names = self.store.names()
        wanted = self.settings["last_profile"]
        for name in sorted(names, key=lambda n: n != wanted):
            if self.open_profile(name, remember=wanted not in names, quiet=True):
                break

    # 시작과 끝
    def start(self):
        QCoreApplication.instance().installNativeEventFilter(self._filter)
        self.register_hotkeys()
        self.update_reader()
        self._app_timer.start()

    def stop(self):
        for hotkey_id in HOTKEY_IDS.values():
            winapi.unregister_hotkey(hotkey_id)
        QCoreApplication.instance().removeNativeEventFilter(self._filter)
        self._app_timer.stop()
        self.reader.stop()

    @property
    def shortcuts(self):
        return self.data["shortcuts"]

    def report(self, key, detail):
        self.error.emit(key, str(detail))

    # 설정
    def save_settings(self):
        try:
            self.store.save_settings()
        except OSError as e:
            self.report("file_error", e)

    def set_setting(self, key, value):
        if self.settings[key] == value and key not in self.failed_hotkeys:
            return
        self.settings[key] = value
        self.save_settings()
        if key in HOTKEY_IDS:
            self.register_hotkeys()
            self.status_changed.emit()
        self.settings_changed.emit()
        if key in ("auto_switch", "fallback_profile"):
            self.follow_app()

    def register_hotkeys(self):
        self.failed_hotkeys.clear()
        for hotkey_id in HOTKEY_IDS.values():
            winapi.unregister_hotkey(hotkey_id)
        for key, hotkey_id in HOTKEY_IDS.items():
            names = keys.split_combo(self.settings[key])
            mods = [n for n in names if n in keys.MODIFIERS]
            rest = [n for n in names if n not in keys.MODIFIERS]
            if not names:
                continue
            if len(rest) != 1 or not mods or rest[0] not in keys.VK or not winapi.register_hotkey(
                    hotkey_id, mods, keys.VK[rest[0]]):
                self.failed_hotkeys.add(key)

    def working_hotkey(self):
        """안내 창 단축키의 표기. 꺼져 있거나 등록하지 못했으면 빈 글자."""
        if "hotkey_overlay" in self.failed_hotkeys:
            return ""
        return keys.combo_text(self.settings["hotkey_overlay"])

    def on_hotkey(self, hotkey_id):
        if self.capture is not None:
            return
        (self.overlay_requested if hotkey_id == HOTKEY_IDS["hotkey_overlay"] else self.add_requested).emit()

    # 키 읽기
    def reading(self):
        # 단축키를 입력받는 동안에는 프로필 설정과 상관없이 읽는다.
        return self.capture is not None or (not self.paused and self.data["metadata"]["detect_keys"])

    def update_reader(self):
        if self.reading():
            self.reader.start()
        else:
            self.reader.stop()
            self.clear_keys()
        self.status_changed.emit()

    def set_paused(self, paused):
        self.paused = paused
        self.update_reader()

    def set_capture(self, target):
        self.capture = target
        self.clear_keys()
        self.update_reader()

    def held(self):
        """실제로 누르고 있는 키"""
        return {keys.base_key(k) for k in self.pressed}

    def active(self):
        """누르고 있는 키와 화면에서 클릭해 둔 조합키"""
        return self.held() | self.virtual

    def clear_keys(self):
        self._stuck_timer.stop()
        self._stop_hold()
        if self.pressed or self.virtual:
            self.pressed.clear()
            self.virtual.clear()
            self.keys_changed.emit()

    def toggle_virtual(self, modifier):
        self.virtual ^= {modifier}
        self.keys_changed.emit()

    def _should_show(self, name):
        """다른 앱에서 치는 글자는 메모가 있을 때만 보여 준다. 비밀번호가 화면에 드러나는 것을 줄인다."""
        base = keys.base_key(name)
        if base in keys.MODIFIERS or base in keys.TOGGLES or self.settings["show_all_keys"] or self.held() & keys.STRONG:
            return True
        if self.own_window_active():
            return not self.typing_here()
        if keys.lookup(self.shortcuts, self.held() | {base}, base):
            return True
        # Q+W처럼 글자끼리 누르는 조합은 첫 키부터 보여 줘야 알아볼 수 있다.
        chords = (set(keys.split_combo(combo)) for combo in self.shortcuts)
        return any(base in names and not names & keys.STRONG and len(names - set(keys.MODIFIERS)) > 1
                   for names in chords)

    def on_press(self, name, vk=None):
        if self.capture is not None:
            self.capture.key_pressed(keys.base_key(name))
            return
        if not self.reading() or name in self.pressed or not self._should_show(name):
            if name not in self.pressed:
                self._stop_hold()
            return
        self.pressed[name] = vk
        base = keys.base_key(name)
        # 화면에서 클릭한 조합키는 이 앱 안에서 누를 때만 함께 누른 것으로 본다.
        active = self.active() if self.own_window_active() else self.held()
        combo = keys.lookup(self.shortcuts, active, base)
        if combo:
            self.last_combo = combo
        elif base not in keys.MODIFIERS and (base not in keys.TOGGLES or self.own_window_active()):
            # 다른 앱에서 글을 쓰다가 한/영을 눌러도 보고 있던 설명은 그대로 둔다.
            # 이 앱에서 Tab과 Space로 버튼까지 갈 때도 고치려던 단축키가 바뀌지 않게 한다.
            if not (base in NAVIGATION and not active & keys.STRONG and self.own_window_active()):
                self.last_combo = keys.join_combo(active & set(keys.MODIFIERS) | {base})
        self._stuck_timer.start()
        if active <= keys.STRONG and self.settings["hold_ms"]:
            self._hold_timer.start(self.settings["hold_ms"])
        else:
            self._hold_timer.stop()
        self.keys_changed.emit()

    def on_release(self, name):
        if self.capture is not None:
            self.capture.key_released(keys.base_key(name))
            return
        if name in self.pressed:
            del self.pressed[name]
            self._after_release()

    def _after_release(self):
        if not self.pressed:
            self._stuck_timer.stop()
        if not self.held() & keys.STRONG:
            self._stop_hold()
        self.keys_changed.emit()

    def drop_stuck_keys(self):
        """잠금 화면이나 관리자 권한 창에서는 키를 뗀 신호가 오지 않으므로 실제 상태와 맞춘다."""
        stuck = [name for name, vk in self.pressed.items() if not winapi.is_key_down(vk)]
        for name in stuck:
            del self.pressed[name]
        if stuck:
            self._after_release()

    def _start_hold(self):
        self._holding = True
        self.hold_changed.emit(True)

    def _stop_hold(self):
        self._hold_timer.stop()
        if self._holding:
            self._holding = False
            self.hold_changed.emit(False)

    # 쓰는 앱 따라가기
    def check_app(self):
        found = winapi.foreground_app()
        if found is None or found == (self.app, self.app_elevated):
            return
        self.app, self.app_elevated = found
        self.follow_app()

    def follow_app(self):
        name = self._app_map.get(self.app.lower())
        self.app_linked = name is not None
        if self.settings["auto_switch"] and self.capture is None and self.app:
            target = name or self.settings["fallback_profile"]
            if target and target != self.profile and target in self.store.names():
                self.open_profile(target, remember=False, quiet=True)
        self.status_changed.emit()

    # 프로필
    def open_profile(self, name, remember=True, quiet=False):
        """quiet이면 읽지 못해도 창을 띄우지 않고 지금 프로필을 그대로 둔다."""
        data = {"metadata": {"apps": [], "detect_keys": True}, "shortcuts": {}}
        if name:
            try:
                data = self.store.load(name)
                if name in self.unreadable:
                    self.unreadable.discard(name)
                    self._app_map = self.store.app_map()
            except (OSError, ValueError):
                known = name in self.unreadable
                self.unreadable.add(name)
                if quiet:
                    if not known:
                        self.message.emit("bad_profile|" + name, False)
                    return False
                self.report("bad_profile", name)
                name = None
        self.profile, self.data = name, data
        self.last_combo = ""
        self.clear_keys()
        if remember and name and self.settings["last_profile"] != name:
            self.settings["last_profile"] = name
            self.save_settings()
        if self._app_timer.isActive():
            self.update_reader()
        self.profile_changed.emit()
        return True

    def refresh_profiles(self):
        self.unreadable.clear()
        self._app_map = self.store.app_map()
        self.app_linked = self.app.lower() in self._app_map
        self.profiles_changed.emit()
        self.status_changed.emit()

    def _write(self, name, data):
        try:
            self.store.save(name, data)
        except (OSError, ValueError) as e:
            self.report("file_error", e)
            return False
        if name == self.profile:
            self.data = data
            self.profile_changed.emit()
        return True

    def _change(self, name, edit):
        """프로필을 읽어 고친 뒤 바로 저장한다. 되돌릴 수 있게 이전 내용을 남긴다."""
        try:
            # 파일을 직접 고쳤을 수 있으므로 열려 있는 프로필도 다시 읽는다.
            before = self.store.load(name)
        except FileNotFoundError:
            if name != self.profile:
                self.report("bad_profile", name)
                return False
            before = copy.deepcopy(self.data)
        except (OSError, ValueError):
            self.report("bad_profile", name)
            return False
        data = copy.deepcopy(before)
        edit(data["shortcuts"])
        if data == before:
            if name == self.profile and before != self.data:
                self.data = before
                self.profile_changed.emit()
            return True
        if not self._write(name, data):
            return False
        old, new = before["shortcuts"], data["shortcuts"]
        changes = {c: old.get(c) for c in {*old, *new} if old.get(c) != new.get(c)}
        self._undo = (self._undo + [(name, changes, None)])[-50:]
        return True

    def set_note(self, combo, desc, pin=None, old_combo=None, profile=None):
        name = profile or self.profile
        if not name or not combo:
            return False

        def edit(shortcuts):
            info = dict(shortcuts.get(old_combo or combo, {}), desc=desc)
            if pin is not None:
                info["pin"] = pin
            if not info.get("pin"):
                info.pop("pin", None)
            if old_combo and old_combo != combo:
                shortcuts.pop(old_combo, None)
            shortcuts[combo] = info

        last = self._undo
        if not self._change(name, edit):
            return False
        self.message.emit("saved|" + combo, self._undo is not last)
        return True

    def delete_note(self, combo, profile=None):
        name = profile or self.profile
        last = self._undo
        if not name or not self._change(name, lambda s: s.pop(combo, None)):
            return False
        self.message.emit("deleted|" + combo, self._undo is not last)
        return True

    def toggle_pin(self, combo):
        info = self.shortcuts.get(combo)
        if info:
            self.set_note(combo, info.get("desc", ""), pin=not info.get("pin"))

    def undo(self):
        while self._undo:
            name, changes, whole = self._undo[-1]
            if name not in self.store.names():
                self._undo.pop()
                continue
            try:
                data = self.store.load(name)
            except (OSError, ValueError):
                self.report("bad_profile", name)
                return
            if whole:
                data = copy.deepcopy(whole)
                self._drop_linked(name, data)
            else:
                # 그때 바꾼 메모만 되돌리고, 이름과 연결 앱과 그 뒤에 고친 내용은 그대로 둔다.
                for combo, info in changes.items():
                    if info is None:
                        data["shortcuts"].pop(combo, None)
                    else:
                        data["shortcuts"][combo] = info
            if self._write(name, data):
                self._undo.pop()
                if whole:
                    self.refresh_profiles()
                    self.update_reader()
                if name != self.profile:
                    self.open_profile(name)
                done = f"undone_profile|{name}" if whole else f"undone|{name}|" + "\n".join(changes)
                self.message.emit(done, bool(self._undo))
            return

    def save_profile(self, old_name, name, apps, detect_keys):
        """새 프로필을 만들거나(old_name=None) 이름과 연결 앱을 바꾼다. 실패하면 이유(문구 이름)를 돌려준다."""
        if not is_valid_name(name):
            return "bad_name"
        existing = self.store.existing_name(name)
        if existing and existing != old_name:
            return "profile_exists"
        try:
            data = self.store.load(old_name) if old_name else {"metadata": {"app_name": name}, "shortcuts": {}}
            data["metadata"].update(apps=apps, detect_keys=detect_keys)
            self.store.save(old_name or name, data)
            if old_name and old_name != name:
                self.store.path(old_name).rename(self.store.path(name))
                self._undo = [(name if n == old_name else n, *rest) for n, *rest in self._undo]
                for key in ("last_profile", "fallback_profile"):
                    if self.settings[key] == old_name:
                        self.settings[key] = name
                self.save_settings()
        except (OSError, ValueError) as e:
            self.report("file_error", e)
            return ""
        # 앱 하나는 프로필 하나에만 연결한다.
        taken, moved = {a.lower() for a in apps}, None
        for other in self.store.names():
            if other == name:
                continue
            try:
                data = self.store.load(other)
                kept = [a for a in data["metadata"]["apps"] if a.lower() not in taken]
                if kept != data["metadata"]["apps"]:
                    data["metadata"]["apps"] = kept
                    self.store.save(other, data)
                    moved = moved or other
            except (OSError, ValueError):
                continue
        self.open_profile(name)
        self.refresh_profiles()
        self.moved_from = moved
        if moved:
            self.message.emit(f"links_moved|{moved}|{name}", False)
        return None

    def link_apps(self, name, apps):
        """이미 있는 프로필에 앱을 더 연결한다."""
        try:
            meta = self.store.load(name)["metadata"]
        except (OSError, ValueError):
            self.report("bad_profile", name)
            return False
        known = {a.lower() for a in meta["apps"]}
        new = [a for a in apps if a.lower() not in known]
        if self.save_profile(name, name, meta["apps"] + new, meta["detect_keys"]) is not None:
            return False
        if not self.moved_from:       # 다른 프로필에서 옮겨 왔다는 안내를 덮지 않는다.
            self.message.emit(f"linked|{', '.join(apps)}|{name}", False)
        return True

    def delete_profile(self, name):
        path = str(self.store.path(name))
        moved = QFile.moveToTrash(path)
        if not (moved[0] if isinstance(moved, tuple) else moved):
            self.report("file_error", path)
            return
        self._undo = [entry for entry in self._undo if entry[0] != name]
        if name == self.profile:
            names = self.store.names()
            self.open_profile(names[0] if names else None)
        self.refresh_profiles()

    def _drop_linked(self, name, data):
        """다른 프로필에 이미 연결된 앱을 빼고, 뺀 앱을 돌려준다."""
        linked = {app for app, owner in self.store.app_map().items() if owner != name}
        apps = data["metadata"]["apps"]
        data["metadata"]["apps"] = [a for a in apps if a.lower() not in linked]
        return [a for a in apps if a.lower() in linked]

    def import_profile(self, name, data):
        """같은 이름의 프로필이 있으면 바꾸고, 되돌릴 수 있게 이전 메모를 남긴다."""
        old = None
        if name in self.store.names():
            try:
                old = self.store.load(name)
            except (OSError, ValueError):
                pass
        meta = data["metadata"]
        if old and not meta["apps"]:
            # 예전 버전의 파일에는 연결 앱이 없으므로 지금 연결을 지킨다.
            meta.update(apps=old["metadata"]["apps"], detect_keys=old["metadata"]["detect_keys"])
        clash = self._drop_linked(name, data)
        try:
            self.store.save(name, data)
        except (OSError, ValueError) as e:
            self.report("file_error", e)
            return
        self._undo = [e for e in self._undo if e[0] != name] + ([(name, None, old)] if old else [])
        self.open_profile(name)
        self.refresh_profiles()
        text = f"imported_unlinked|{name}|{', '.join(clash)}" if clash else f"imported|{name}"
        self.message.emit(text, bool(old))
