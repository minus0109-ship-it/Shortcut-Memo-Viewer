"""단축키 편집, 프로필, 설정 창."""
import re

from PyQt6.QtCore import QEvent, QObject, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import (QCheckBox, QColorDialog, QComboBox, QDialog, QFormLayout, QGridLayout, QHBoxLayout,
                             QLabel, QLineEdit, QPushButton, QScrollArea, QSlider, QVBoxLayout, QWidget)

from . import i18n, keys, store, theme, winapi
from .i18n import tr


def plain(text):
    """버튼과 메뉴에서 &가 밑줄로 바뀌지 않게 한다."""
    return text.replace("&", "&&")


def grow(dialog):
    """안내 문구가 늘어도 글자가 잘리지 않게 창을 아래로 키운다. 화면 밖으로는 나가지 않는다."""
    if not dialog.isVisible():
        return
    dialog.layout().activate()
    area = dialog.screen().availableGeometry()
    need = min(dialog.layout().totalHeightForWidth(dialog.width()), area.height() - 40)
    if need > dialog.height():
        dialog.resize(dialog.width(), need)
        frame = dialog.frameGeometry()
        if frame.bottom() > area.bottom():
            dialog.move(frame.x(), max(area.top(), area.bottom() + 1 - frame.height()))


class CaptureField(QPushButton):
    """클릭하거나 초점을 받으면 누른 단축키를 받아 적는 칸."""
    captured = pyqtSignal(str)

    def __init__(self, controller, combo="", auto=False, label="", keep=False, empty="press_here", parent=None):
        super().__init__(parent)
        self.c = controller
        self.label = label
        self.empty = empty        # 단축키가 없을 때 보일 문구
        self.keep = keep          # Win+V처럼 다른 창이 앞으로 나오는 단축키도 받아 적는지
        self.combo = combo
        self.auto = auto          # 초점만 받아도 바로 입력을 기다리는지
        self.listening = False
        self.held, self.seen, self.ignored = set(), set(), set()
        self.setAutoDefault(False)
        self.clicked.connect(self.begin)
        self.show_combo()

    def show_combo(self):
        if self.listening:
            self.setText(keys.combo_text(keys.join_combo(self.seen), i18n.lang()) if self.seen else tr("press_now"))
        else:
            self.setText(keys.combo_text(self.combo, i18n.lang()) if self.combo else tr(self.empty))
        self.setAccessibleName(f"{self.label}: {self.text()}")

    def set_combo(self, combo):
        self.combo = combo
        self.show_combo()

    def begin(self):
        if not self.listening:
            self.listening = True
            self.held, self.seen = set(), set()
            # 이 창을 연 Ctrl+N처럼 이미 누르고 있던 키는 뗄 때까지 무시한다.
            self.ignored = {n for n, vk in keys.VK.items() if winapi.IS_WINDOWS and winapi.is_key_down(vk)}
            self.c.set_capture(self)
            self.show_combo()

    def end(self):
        if self.listening:
            self.listening = False
            if self.c.capture is self:
                self.c.set_capture(None)
            self.show_combo()

    # 키 읽기에서 부른다
    def key_pressed(self, name):
        if name in self.ignored or (name in keys.TOGGLES and self.held):
            return
        self.held.add(name)
        self.seen = set(self.held)
        self.show_combo()

    def key_released(self, name):
        self.ignored.discard(name)
        if name not in self.held:
            return
        self.held.discard(name)
        if self.held and self.seen <= set(keys.MODIFIERS):
            return
        self.finish()

    def finish(self):
        combo = keys.join_combo(self.seen)
        self.combo = combo
        self.end()
        self.captured.emit(combo)

    def event(self, event):
        # 입력을 기다리는 동안에는 Tab, Enter, Esc도 창이 아니라 이 칸이 받는다.
        if self.listening and event.type() in (QEvent.Type.ShortcutOverride, QEvent.Type.KeyPress,
                                               QEvent.Type.KeyRelease):
            event.accept()
            return True
        return super().event(event)

    def focusInEvent(self, event):
        super().focusInEvent(event)
        if self.auto and not self.combo and event.reason() != Qt.FocusReason.ActiveWindowFocusReason:
            self.begin()

    def focusOutEvent(self, event):
        super().focusOutEvent(event)
        if (self.listening and self.keep and event.reason() == Qt.FocusReason.ActiveWindowFocusReason
                and self.held - set(keys.MODIFIERS)):
            self.finish()
        else:
            self.end()

    def hideEvent(self, event):
        self.end()
        super().hideEvent(event)


class NoteDialog(QDialog):
    def __init__(self, controller, combo="", existing=False, parent=None):
        super().__init__(parent)
        self.c = controller
        self.profile = controller.profile       # 창을 연 동안 프로필이 바뀌어도 처음 프로필에 저장한다.
        self.shortcuts = dict(controller.shortcuts)
        self.old_combo = combo if existing else None
        self.setWindowTitle(tr("edit_title") if existing else tr("add"))
        self.setMinimumWidth(460)

        box = QVBoxLayout(self)
        box.setSpacing(10)
        box.setContentsMargins(20, 18, 20, 18)
        self.auto_desc, self.auto_pin = None, False     # 이미 있는 메모에서 자동으로 채운 설명과 고정
        top = QHBoxLayout()
        self.target = QLabel(tr("to_profile", self.profile or ""))
        self.target.setObjectName("muted")
        self.target.setWordWrap(True)
        top.addWidget(self.target, 1)
        self.make_button = QPushButton(tr("make_profile", plain(controller.app)))
        self.make_button.setAutoDefault(False)
        self.make_button.clicked.connect(self.make_profile)
        self.make_button.setVisible(bool(controller.app) and not controller.app_linked and not existing)
        top.addWidget(self.make_button)
        box.addLayout(top)

        self.field = CaptureField(controller, combo, auto=not combo, label=tr("keys"), keep=True)
        self.field.setMinimumHeight(54)
        self.field.captured.connect(self.on_captured)
        box.addWidget(self.field)

        row = QHBoxLayout()
        pick = QLabel(tr("pick"))
        pick.setObjectName("muted")
        row.addWidget(pick)
        self.mods = {}
        for m in keys.DISPLAY_ORDER:
            button = QPushButton(keys.key_text(m))
            button.setCheckable(True)
            button.setAutoDefault(False)
            button.clicked.connect(self.on_picked)
            self.mods[m] = button
            row.addWidget(button)
        self.key_box = QComboBox()
        self.key_box.setAccessibleName(tr("no_key"))
        self.key_box.activated.connect(self.on_picked)
        row.addWidget(self.key_box, 1)
        box.addLayout(row)

        box.addWidget(QLabel(tr("desc")))
        self.desc = QLineEdit(self.shortcuts.get(combo, {}).get("desc", "") if combo else "")
        self.desc.setPlaceholderText(tr("desc_hint"))
        self.desc.setAccessibleName(tr("desc"))
        self.desc.textChanged.connect(self.refresh)
        box.addWidget(self.desc)
        self.needed = ProfileDialog.hint(tr("desc_needed"))
        box.addWidget(self.needed)
        self.pin = QCheckBox(tr("pin"))
        self.pin.setChecked(bool(self.shortcuts.get(combo, {}).get("pin")))
        box.addWidget(self.pin)
        self.notice = QLabel()
        self.notice.setTextFormat(Qt.TextFormat.PlainText)
        self.notice.setObjectName("warn")
        self.notice.setWordWrap(True)
        box.addWidget(self.notice)

        buttons = QHBoxLayout()
        if existing:
            delete = QPushButton(tr("delete"))
            delete.setAutoDefault(False)
            delete.clicked.connect(self.delete)
            buttons.addWidget(delete)
        buttons.addStretch(1)
        cancel = QPushButton(tr("cancel"))
        cancel.setAutoDefault(False)
        cancel.clicked.connect(self.reject)
        buttons.addWidget(cancel)
        self.next_button = QPushButton(tr("save_next"))
        self.next_button.setAutoDefault(False)
        self.next_button.clicked.connect(self.save_next)
        self.next_button.setVisible(not existing)
        buttons.addWidget(self.next_button)
        self.save_button = QPushButton(tr("save"))
        self.save_button.setObjectName("primary")
        self.save_button.setDefault(True)
        self.save_button.clicked.connect(self.save)
        buttons.addWidget(self.save_button)
        box.addLayout(buttons)

        self.sync_picker()
        self.refresh()
        (self.desc if combo else self.field).setFocus()

    def showEvent(self, event):
        super().showEvent(event)
        grow(self)
        if self.field.auto and not self.field.combo:
            self.field.begin()

    def sync_picker(self):
        names = keys.split_combo(self.field.combo)
        rest = [n for n in names if n not in keys.MODIFIERS]
        for m, button in self.mods.items():
            button.setChecked(m in names)
        self.key_box.clear()
        self.key_box.addItem(tr("no_key"), "")
        current = keys.join_combo(rest)
        choices = [k for k in keys.VK if k not in keys.MODIFIERS] + list(keys.MOUSE)
        if current and current not in choices:
            self.key_box.addItem(keys.combo_text(current, i18n.lang()), current)
        groups = (lambda k: len(k) == 1 and k.isalpha(), str.isdigit, lambda k: re.fullmatch(r"f\d+", k),
                  lambda k: k not in keys.MOUSE, lambda k: True)
        choices.sort(key=lambda k: next(i for i, g in enumerate(groups) if g(k)))
        for k in choices:
            self.key_box.addItem(keys.key_text(k, i18n.lang()), k)
        self.key_box.setCurrentIndex(max(0, self.key_box.findData(current)))

    def on_captured(self, combo):
        self.sync_picker()
        self.load_existing()
        self.desc.setFocus()
        self.refresh()

    def on_picked(self):
        names = [m for m, b in self.mods.items() if b.isChecked()] + keys.split_combo(self.key_box.currentData() or "")
        self.field.set_combo(keys.join_combo(names))
        self.load_existing()
        self.refresh()

    def load_existing(self):
        """이미 있는 단축키를 고르면 지금 설명을 보여 줘서 바로 고칠 수 있게 한다."""
        if self.old_combo:
            return
        # 다른 단축키에서 가져와 고치지 않은 설명과 고정은 남기지 않는다.
        if self.auto_desc == self.desc.text():
            self.desc.clear()
        if self.auto_pin:
            self.pin.setChecked(False)
        self.auto_desc, self.auto_pin = None, False
        info = self.shortcuts.get(self.field.combo)
        if info and not self.desc.text().strip():
            self.desc.setText(info.get("desc", ""))
            self.desc.selectAll()
            self.auto_desc = self.desc.text()
        if info and info.get("pin") and not self.pin.isChecked():
            self.pin.setChecked(True)
            self.auto_pin = True

    def make_profile(self):
        """쓰던 앱의 프로필을 만들고 이 메모를 거기에 저장한다."""
        if ProfileDialog(self.c, None, self.c.app, self).exec():
            self.profile, self.shortcuts = self.c.profile, dict(self.c.shortcuts)
            self.target.setText(tr("to_profile", self.profile))
            self.make_button.hide()
            self.load_existing()
            self.refresh()
        (self.desc if self.field.combo else self.field).setFocus()

    def refresh(self):
        combo, text = self.field.combo, self.desc.text().strip()
        info = self.shortcuts.get(combo)
        clash = bool(info) and combo != self.old_combo and info.get("desc", "") != text
        self.notice.setText(tr("exists", info.get("desc", "")) if clash else "")
        self.notice.setVisible(clash)
        ready = bool(combo and text)
        self.needed.setVisible(bool(combo) and not text)
        self.save_button.setEnabled(ready)
        self.next_button.setEnabled(ready)
        grow(self)

    def store_note(self):
        combo, text = self.field.combo, self.desc.text().strip()
        return bool(combo and text) and self.c.set_note(
            combo, text, self.pin.isChecked(), self.old_combo, self.profile)

    def save(self):
        if self.store_note():
            self.accept()

    def save_next(self):
        if self.store_note():
            if self.c.profile == self.profile:
                self.shortcuts = dict(self.c.shortcuts)
            self.auto_desc, self.auto_pin = None, False
            self.desc.clear()
            self.pin.setChecked(False)
            self.field.set_combo("")
            self.sync_picker()
            self.refresh()
            self.field.setFocus()
            self.field.begin()

    def delete(self):
        if self.c.delete_note(self.old_combo, self.profile):
            self.accept()


class ProfileDialog(QDialog):
    def __init__(self, controller, name=None, app="", parent=None):
        super().__init__(parent)
        self.c = controller
        self.old_name = name
        self.setWindowTitle(tr("profile_options" if name else "new_profile").rstrip("…"))
        self.setMinimumWidth(460)
        meta = controller.data["metadata"] if name else {"apps": [app] if app else [], "detect_keys": True}
        box = QVBoxLayout(self)
        box.setSpacing(8)
        box.setContentsMargins(20, 18, 20, 18)
        suggested = re.sub(r"\.exe$", "", app, flags=re.I)
        box.addWidget(QLabel(tr("name")))
        self.name = QLineEdit(name or suggested[:1].upper() + suggested[1:])
        self.name.setAccessibleName(tr("name"))
        box.addWidget(self.name)
        box.addSpacing(6)
        box.addWidget(QLabel(tr("apps")))
        row = QHBoxLayout()
        self.apps = QLineEdit(", ".join(meta["apps"]))
        self.apps.setAccessibleName(tr("apps"))
        self.apps.setPlaceholderText("chrome.exe, msedge.exe")
        row.addWidget(self.apps, 1)
        if controller.app:
            add = QPushButton(tr("use_current", controller.app))
            add.setAutoDefault(False)
            add.clicked.connect(self.add_current)
            row.addWidget(add)
        box.addLayout(row)
        box.addWidget(self.hint(tr("apps_hint")))
        box.addSpacing(6)
        self.detect = QCheckBox(tr("detect"))
        self.detect.setChecked(meta["detect_keys"])
        box.addWidget(self.detect)
        box.addWidget(self.hint(tr("detect_hint")))
        self.notice = self.hint("")
        self.notice.setTextFormat(Qt.TextFormat.PlainText)
        self.notice.setObjectName("warn")
        box.addWidget(self.notice)
        self.link = QPushButton()
        self.link.setAutoDefault(False)
        self.link.clicked.connect(self.link_existing)
        self.link.hide()
        box.addWidget(self.link, 0, Qt.AlignmentFlag.AlignLeft)
        self.name.textChanged.connect(self.link.hide)
        self.apps.textChanged.connect(lambda: self.app_list() or self.link.hide())
        self.detect.toggled.connect(lambda: self.link.isHidden() or self.offer_link())
        buttons = QHBoxLayout()
        buttons.addStretch(1)
        cancel = QPushButton(tr("cancel"))
        cancel.setAutoDefault(False)
        cancel.clicked.connect(self.reject)
        buttons.addWidget(cancel)
        save = QPushButton(tr("save"))
        save.setObjectName("primary")
        save.setDefault(True)
        save.clicked.connect(self.save)
        buttons.addWidget(save)
        box.addLayout(buttons)
        self.name.selectAll()

    def showEvent(self, event):
        super().showEvent(event)
        grow(self)

    @staticmethod
    def hint(text):
        label = QLabel(text)
        label.setObjectName("muted")
        label.setWordWrap(True)
        return label

    def app_list(self):
        result = []
        for app in self.apps.text().split(","):
            app = app.strip()
            if app and not app.lower().endswith(".exe"):
                app += ".exe"
            if app and app.lower() not in {a.lower() for a in result}:
                result.append(app)
        return result

    def add_current(self):
        apps = self.app_list()
        if self.c.app.lower() not in {a.lower() for a in apps}:
            self.apps.setText(", ".join(apps + [self.c.app]))

    def save(self):
        name = self.name.text().strip()
        self.link.hide()
        if not name:
            self.notice.setText(tr("name_needed"))
            grow(self)
            return
        problem = self.c.save_profile(self.old_name, name, self.app_list(), self.detect.isChecked())
        if problem is None:
            self.accept()
        elif problem:
            self.notice.setText(tr(problem, name))
            if problem == "profile_exists" and not self.old_name and self.app_list():
                self.existing = self.c.store.existing_name(name)
                self.offer_link()
            grow(self)

    def offer_link(self):
        """같은 이름의 프로필에 연결하는 버튼. 키 읽기 설정이 고른 것과 다르면 미리 알린다."""
        text = tr("profile_exists", self.existing)
        try:
            detect = self.c.store.load(self.existing)["metadata"]["detect_keys"]
        except (OSError, ValueError):
            detect = self.detect.isChecked()
        if detect != self.detect.isChecked():
            text += "\n" + tr("link_keeps_on" if detect else "link_keeps_off")
        self.notice.setText(text)
        self.link.setText(tr("link_to", plain(self.existing)))
        self.link.show()
        grow(self)

    def link_existing(self):
        if self.app_list() and self.c.link_apps(self.existing, self.app_list()):
            self.accept()


class WheelGuard(QObject):
    """설정 창을 휠로 내릴 때 마우스 아래에 있는 값이 바뀌지 않게 한다."""

    def eventFilter(self, target, event):
        if event.type() == QEvent.Type.Wheel:
            event.ignore()
            return True
        return False


class SettingsDialog(QDialog):
    """바꾸면 바로 적용된다."""

    def __init__(self, controller, parent=None):
        super().__init__(parent)
        self.c = controller
        self.setWindowTitle(tr("settings"))
        self.wheel_guard = WheelGuard(self)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 12)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        page = QWidget()
        page.setObjectName("page")
        scroll.setWidget(page)
        outer.addWidget(scroll)
        self.form = QFormLayout(page)
        self.form.setContentsMargins(22, 18, 22, 8)
        self.form.setVerticalSpacing(9)
        self.form.setHorizontalSpacing(18)

        self.section("look")
        self.choice("lang", "language", [("한국어", "ko"), ("English", "en")], i18n.lang())
        self.choice("theme", "theme", [(tr("theme_system"), "system"), (tr("theme_light"), "light"),
                                       (tr("theme_dark"), "dark")])
        self.slider("text_size", "text_size", 100, 225, 25)
        names = store.layouts()
        self.choice("layout", "layout", [
            (tr("layout_name", n[:-3]) if re.fullmatch(r"\d+key", n) else n, n) for n in names])
        self.color_row()

        self.section("guide_group")
        self.warnings = {}
        for key in ("hotkey_overlay", "hotkey_add"):
            self.hotkey(key)
        self.choice("overlay_view", "view", [(tr("view_keyboard"), "keyboard"), (tr("view_list"), "list")])
        self.slider("overlay_opacity", "opacity", 40, 100, 5)
        self.check("overlay_click_through", "click_through")
        self.choice("hold_ms", "hold", [(tr("hold_off"), 0)] + [(tr("seconds", ms / 1000), ms)
                                                                for ms in (500, 900, 1500)])

        self.section("behavior")
        self.check("auto_switch", "auto_switch")
        self.choice("fallback_profile", "fallback", [(tr("fallback_keep"), "")] + [
            (n, n) for n in controller.store.names()])
        self.check("show_all_keys", "show_all", "show_all_hint")
        self.check("close_to_tray", "close_to_tray")
        if winapi.IS_WINDOWS:
            auto = QCheckBox(tr("autostart"))
            auto.setChecked(winapi.autostart_enabled(store.APP_NAME))
            auto.toggled.connect(self.set_autostart)
            self.form.addRow(auto)
        privacy = QLabel(tr("privacy"))
        privacy.setObjectName("muted")
        privacy.setWordWrap(True)
        self.form.addRow(privacy)

        row = QHBoxLayout()
        row.setContentsMargins(22, 0, 22, 0)
        row.addStretch(1)
        close = QPushButton(tr("close"))
        close.setObjectName("primary")
        close.clicked.connect(self.accept)
        row.addWidget(close)
        outer.addLayout(row)
        self.page = page
        self.fitted = None
        self.fit()
        # 글자 크기나 언어를 바꾸면 새 모양이 적용된 뒤에 창 크기를 다시 맞춘다.
        self.fit_timer = QTimer(self, singleShot=True, interval=0)
        self.fit_timer.timeout.connect(self.fit)
        controller.settings_changed.connect(self.fit_timer.start)

    def showEvent(self, event):
        super().showEvent(event)
        self.fit_timer.start()

    def fit(self):
        """내용이 가로로 잘리지 않게 창을 키운다. 줄이지는 않고, 화면 밖으로 나가지도 않는다."""
        hint, area = self.page.sizeHint(), self.screen().availableGeometry()
        if hint == self.fitted:       # 사용자가 줄여 놓은 창은 내용이 커질 때만 다시 키운다.
            return
        before, self.fitted = self.fitted, hint
        width, height = min(hint.width() + 40, area.width() - 80), min(hint.height() + 80, area.height() - 80)
        if self.isVisible():
            width = max(width, self.width()) if hint.width() > before.width() else self.width()
            height = max(height, self.height()) if hint.height() > before.height() else self.height()
        self.resize(width, height)
        if self.isVisible():
            frame = self.frameGeometry()
            self.move(max(area.left(), min(frame.x(), area.right() + 1 - frame.width())),
                      max(area.top(), min(frame.y(), area.bottom() + 1 - frame.height())))

    def section(self, key):
        label = QLabel(tr(key))
        label.setObjectName("section")
        if self.form.rowCount():
            label.setContentsMargins(0, 12, 0, 0)
        self.form.addRow(label)

    def choice(self, key, label, items, current=None):
        box = QComboBox()
        box.installEventFilter(self.wheel_guard)
        box.setAccessibleName(tr(label))
        for text, value in items:
            box.addItem(text, value)
        box.setCurrentIndex(max(0, box.findData(self.c.settings[key] if current is None else current)))
        box.activated.connect(lambda: self.c.set_setting(key, box.currentData()))
        text = QLabel(tr(label))
        text.setWordWrap(True)
        self.form.addRow(text, box)
        return box

    def check(self, key, label, hint=None):
        box = QCheckBox(tr(label))
        box.setChecked(self.c.settings[key])
        box.toggled.connect(lambda on: self.c.set_setting(key, on))
        self.form.addRow(box)
        if hint:
            self.form.addRow(ProfileDialog.hint(tr(hint)))

    def slider(self, key, label, low, high, step):
        row = QHBoxLayout()
        bar = QSlider(Qt.Orientation.Horizontal)
        bar.installEventFilter(self.wheel_guard)
        bar.setAccessibleName(tr(label))
        bar.setRange(low // step, high // step)
        bar.setPageStep(1)
        bar.setValue(round(self.c.settings[key] / step))
        value = QLabel(f"{self.c.settings[key]}%")
        bar.valueChanged.connect(lambda v: value.setText(f"{v * step}%"))
        # 끄는 동안 창이 계속 바뀌지 않게 놓은 뒤에 적용한다.
        bar.sliderReleased.connect(lambda: self.c.set_setting(key, bar.value() * step))
        bar.valueChanged.connect(lambda v: bar.isSliderDown() or self.c.set_setting(key, v * step))
        row.addWidget(bar, 1)
        row.addWidget(value)
        self.form.addRow(tr(label), row)

    def color_row(self):
        grid = QGridLayout()
        self.color_buttons = {}
        for i, key in enumerate(theme.COLOR_KEYS):
            button = QPushButton(tr(key))
            button.setAutoDefault(False)
            button.clicked.connect(lambda _, k=key: self.pick_color(k))
            self.color_buttons[key] = button
            grid.addWidget(button, i // 2, i % 2)
        reset = QPushButton(tr("reset_colors"))
        reset.setAutoDefault(False)
        reset.clicked.connect(self.reset_colors)
        grid.addWidget(reset, 2, 0, 1, 2)
        self.form.addRow(tr("colors"), grid)
        self.paint_colors()
        self.c.settings_changed.connect(self.paint_colors)

    def paint_colors(self):
        colors = theme.colors(self.c.settings)
        for key, button in self.color_buttons.items():
            button.setStyleSheet(f"background: {colors[key]}; color: {theme.text_on(colors[key])};")

    def pick_color(self, key):
        color = QColorDialog.getColor(QColor(theme.colors(self.c.settings)[key]), self)
        if color.isValid():
            self.c.set_setting(key, color.name())

    def reset_colors(self):
        for key in theme.COLOR_KEYS:
            self.c.set_setting(key, "")

    def hotkey(self, key):
        row = QHBoxLayout()
        field = CaptureField(self.c, self.c.settings[key], label=tr(key), empty="hotkey_off")
        row.addWidget(field, 1)
        off = QPushButton(tr("hotkey_remove"))
        off.setAutoDefault(False)
        row.addWidget(off)
        text = QLabel(tr(key))
        text.setWordWrap(True)
        self.form.addRow(text, row)
        warning = QLabel()
        warning.setObjectName("warn")
        warning.setWordWrap(True)
        self.form.addRow(warning)
        self.warnings[key] = warning

        def apply(combo):
            names = set(keys.split_combo(combo))
            if combo and (not names & set(keys.MODIFIERS) or not names - set(keys.MODIFIERS)):
                field.set_combo(self.c.settings[key])
                warning.setText(tr("hotkey_needs_mod"))
                warning.show()
                return
            other = "hotkey_add" if key == "hotkey_overlay" else "hotkey_overlay"
            if combo and combo == self.c.settings[other]:
                field.set_combo(self.c.settings[key])
                warning.setText(tr("hotkey_same", tr(other)))
                warning.show()
                return
            field.set_combo(combo)
            self.c.set_setting(key, combo)
            self.show_hotkey_state()

        field.captured.connect(apply)
        off.clicked.connect(lambda: apply(""))
        self.show_hotkey_state()

    def show_hotkey_state(self):
        for key, warning in self.warnings.items():
            failed = key in self.c.failed_hotkeys
            warning.setText(tr("hotkey_taken") if failed else "")
            warning.setVisible(failed)

    def set_autostart(self, on):
        try:
            winapi.set_autostart(store.APP_NAME, on)
        except OSError as e:
            self.c.report("autostart_error", e)
