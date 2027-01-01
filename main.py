import ctypes
import sys
import os
import json
import re
from PyQt6.QtWidgets import (QApplication, QWidget, QPushButton, QVBoxLayout,
                             QHBoxLayout, QComboBox, QInputDialog, QMessageBox,
                             QFileDialog, QDialog, QColorDialog, QLabel, QGridLayout,
                             QFormLayout, QLineEdit, QSizePolicy, QListWidget, QListWidgetItem)
from PyQt6.QtCore import QThread, pyqtSignal, Qt
from pynput import keyboard
import profile_manager
import settings_manager

LAYOUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "layouts")

global_settings = settings_manager.load_settings()
LANG = global_settings.get("lang", "ko")

TR = {
    "ko": {
        "title": "단축키 메모 뷰어",
        "no_file": "파일 없음",
        "no_profile": "프로필 없음",
        "manage_profile": "프로필 관리",
        "color_setting": "설정",
        "default_desc": "단축키를 누르면 설명이 여기에 표시됩니다.",
        "save_btn": "저장하기",
        "save_confirm": "저장 확인",
        "unsaved_msg": "저장되지 않은 수정사항이 있습니다. 저장하시겠습니까?",
        "modified_msg": "수정된 프로필이 있습니다. 저장하시겠습니까?",
        "warn": "경고",
        "warn_msg1": "먼저 프로필을 생성하거나 선택해주세요.",
        "warn_msg2": "설명을 입력해주세요.",
        "capture_msg": "지정할 조합키를 클릭하거나 누르세요. (취소: ESC)",
        "edit_title": "단축키 편집",
        "saved_list": "저장된 조합 목록 (클릭하여 수정):",
        "single_key": "단일 키 (조합 없음)",
        "other_mod": "함께 누를 키 (선택, 여러 개 가능)",
        "assign_key": "키 추가",
        "clear_mod": "조합 해제",
        "mod_label": "조합키:",
        "desc_label": "설명:",
        "add_update": "목록에 추가 / 수정",
        "del_select": "선택 삭제",
        "done_close": "완료 및 창 닫기",
        "base_color": "기본 키",
        "press_color": "키 입력시",
        "saved_color": "저장된 단축키",
        "multi_color": "멀티 단축키",
        "lang_select": "언어 (Language)",
        "new": "새로 만들기",
        "delete": "삭제",
        "load": "불러오기",
        "export": "내보내기",
        "enter_name": "이름 입력:",
        "del_confirm": "'{0}' 프로필을 삭제하시겠습니까? 되돌릴 수 없습니다.",
        "overwrite_shortcut": "[{0}]에 이미 설명이 있습니다.\n\n지금 설명: {1}\n\n새 설명으로 바꾸시겠습니까?",
        "overwrite_profile": "'{0}' 프로필이 이미 있습니다. 불러온 파일로 바꾸시겠습니까?",
        "profile_exists": "'{0}' 프로필이 이미 있습니다.",
        "bad_name": "프로필 이름으로 쓸 수 없습니다: {0}",
        "bad_profile": "프로필 파일을 읽을 수 없습니다: {0}",
        "bad_layout": "키보드 배열 파일을 읽을 수 없습니다: {0}",
        "file_error": "파일을 처리하지 못했습니다.\n{0}"
    },
    "en": {
        "title": "Shortcut Memo Viewer",
        "no_file": "No File",
        "no_profile": "No Profile",
        "manage_profile": "Manage Profiles",
        "color_setting": "Settings",
        "default_desc": "Press a key to see its description here.",
        "save_btn": "Save",
        "save_confirm": "Save Confirm",
        "unsaved_msg": "Unsaved changes exist. Save now?",
        "modified_msg": "Modified profile exists. Save now?",
        "warn": "Warning",
        "warn_msg1": "Please create or select a profile first.",
        "warn_msg2": "Please enter a description.",
        "capture_msg": "Click or press a key to assign. (ESC to cancel)",
        "edit_title": "Edit Shortcut",
        "saved_list": "Saved Combinations (Click to edit):",
        "single_key": "Single Key",
        "other_mod": "Other keys (optional)",
        "assign_key": "Add Key",
        "clear_mod": "Clear",
        "mod_label": "Modifier:",
        "desc_label": "Desc:",
        "add_update": "Add / Update",
        "del_select": "Delete Selected",
        "done_close": "Done & Close",
        "base_color": "Base Key",
        "press_color": "Pressed",
        "saved_color": "Saved Shortcut",
        "multi_color": "Multi Shortcut",
        "lang_select": "Language",
        "new": "New",
        "delete": "Delete",
        "load": "Load",
        "export": "Export",
        "enter_name": "Enter Name:",
        "del_confirm": "Delete profile '{0}'? This cannot be undone.",
        "overwrite_shortcut": "[{0}] already has a description.\n\nCurrent: {1}\n\nReplace it?",
        "overwrite_profile": "Profile '{0}' already exists. Replace it with the loaded file?",
        "profile_exists": "Profile '{0}' already exists.",
        "bad_name": "This name cannot be used for a profile: {0}",
        "bad_profile": "Could not read the profile file: {0}",
        "bad_layout": "Could not read the layout file: {0}",
        "file_error": "The file operation failed.\n{0}"
    }
}


def tr(key):
    return TR.get(LANG, TR["ko"]).get(key, key)


MODIFIERS = ("ctrl", "alt", "shift", "win")


def split_combo(combo):
    """"ctrl+shift+p"를 키 이름 목록으로 나눈다. "ctrl++"처럼 + 키가 든 조합도 나눈다."""
    return re.findall(r"(?:^|\+)(\+|[^+]+)", combo)


def join_combo(keys):
    def order(k):
        if k in MODIFIERS:
            return MODIFIERS.index(k), k
        return len(MODIFIERS) + (len(k) == 1), k

    return "+".join(sorted(set(keys), key=order))


def combo_text(combo):
    return " + ".join(k.upper() for k in split_combo(combo))


def base_key(key):
    """왼쪽, 오른쪽 구분을 뗀다. (ctrl_l -> ctrl)"""
    return key.split("_")[0] if "_" in key and key != "_" else key


# Windows에서는 Ctrl을 누른 채 글자 키를 누르면 key.char가 제어 문자나 None으로 들어온다.
# 그래서 글자, 숫자, 기호 키는 가상 키 코드로 이름을 정한다. (기호는 US/한국어 배열 기준)
WIN_SYMBOL_KEYS = {
    0xBA: ";", 0xBB: "=", 0xBC: ",", 0xBD: "-", 0xBE: ".", 0xBF: "/",
    0xC0: "`", 0xDB: "[", 0xDC: "\\", 0xDD: "]", 0xDE: "'",
    0x6A: "*", 0x6B: "+", 0x6D: "-", 0x6E: ".", 0x6F: "/"  # 숫자 키패드
}
WIN_MODIFIER_VK = {
    "ctrl_l": 0xA2, "ctrl_r": 0xA3, "shift_l": 0xA0, "shift_r": 0xA1,
    "alt_l": 0xA4, "alt_r": 0xA5, "win_l": 0x5B, "win_r": 0x5C
}


def is_modifier_down(name):
    """조합키가 실제로 눌려 있는지 확인한다. 확인할 수 없는 환경에서는 눌린 것으로 본다."""
    if sys.platform != "win32" or name not in WIN_MODIFIER_VK:
        return True
    return bool(ctypes.windll.user32.GetAsyncKeyState(WIN_MODIFIER_VK[name]) & 0x8000)


def key_to_name(key):
    vk = getattr(key, "vk", None)
    if sys.platform == "win32" and vk is not None:
        if 0x30 <= vk <= 0x39 or 0x41 <= vk <= 0x5A:
            return chr(vk).lower()
        if 0x60 <= vk <= 0x69:
            return str(vk - 0x60)
        if vk in WIN_SYMBOL_KEYS:
            return WIN_SYMBOL_KEYS[vk]
    char = getattr(key, "char", None)
    return char if char else str(key).replace("Key.", "")


class KeyListenerThread(QThread):
    key_pressed = pyqtSignal(str)
    key_released = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.listener = keyboard.Listener(on_press=self.on_press, on_release=self.on_release)

    def run(self):
        with self.listener:
            self.listener.join()

    def stop(self):
        self.listener.stop()
        self.wait(2000)

    def on_press(self, key):
        self.key_pressed.emit(key_to_name(key))

    def on_release(self, key):
        self.key_released.emit(key_to_name(key))


class KeyButton(QPushButton):
    right_clicked = pyqtSignal(str)
    left_clicked = pyqtSignal(str)

    def __init__(self, label, x, y, w, h, settings, parent=None):
        target_str = chr(115) + chr(112) + chr(97) + chr(99) + chr(101)
        display_label = "Spc" if label == "" or label.lower() == target_str else label
        super().__init__(display_label, parent)
        self.label_id = label.lower().strip() or target_str
        self.settings = settings
        self.state = "base"
        unit = 45
        self.setGeometry(int(x * unit), int(y * unit), int(w * unit), int(h * unit))
        self.update_style()

    def update_style(self):
        color = self.settings.get(f"{self.state}_color", self.settings.get("base_color", "#ffffff"))
        self.setStyleSheet(
            f"QPushButton {{ background-color:{color}; border:1px solid #bdc3c7; border-radius:4px; font-size:10px; }} QPushButton:hover {{ background-color:#e0e0e0; }}")

    def set_pressed_style(self):
        color = self.settings.get("press_color", "#ffcccc")
        self.setStyleSheet(
            f"QPushButton {{ background-color:{color}; border:1px solid #d63031; border-radius:4px; font-size:10px; }}")

    def set_multi_style(self):
        color = self.settings.get("multi_color", "#fff2cc")
        self.setStyleSheet(
            f"QPushButton {{ background-color:{color}; border:1px solid #e1b12c; border-radius:4px; font-size:10px; }}")

    def mousePressEvent(self, event):
        super().mousePressEvent(event)
        if event.button() == Qt.MouseButton.RightButton:
            self.right_clicked.emit(self.label_id)
        elif event.button() == Qt.MouseButton.LeftButton:
            self.left_clicked.emit(self.label_id)


class SettingsDialog(QDialog):
    def __init__(self, settings, parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr("color_setting"))
        self.settings = settings
        self.layout = QGridLayout(self)

        self.colors = {
            "base_color": tr("base_color"),
            "press_color": tr("press_color"),
            "saved_color": tr("saved_color"),
            "multi_color": tr("multi_color")
        }
        self.buttons = {}
        row = 0

        self.layout.addWidget(QLabel(tr("lang_select")), row, 0)
        self.lang_combo = QComboBox()
        self.lang_combo.addItems(["한국어", "English"])
        self.lang_combo.setCurrentText("한국어" if LANG == "ko" else "English")
        self.lang_combo.currentTextChanged.connect(self.change_lang)
        self.layout.addWidget(self.lang_combo, row, 1)
        row += 1

        for key, name in self.colors.items():
            self.layout.addWidget(QLabel(name), row, 0)
            btn = QPushButton()
            btn.setStyleSheet(f"background-color: {self.settings.get(key, '#ffffff')};")
            btn.clicked.connect(lambda checked, k=key: self.change_color(k))
            self.layout.addWidget(btn, row, 1)
            self.buttons[key] = btn
            row += 1

    def save(self):
        try:
            settings_manager.save_settings(self.settings)
        except OSError as e:
            QMessageBox.warning(self, tr("warn"), tr("file_error").format(e))

    def change_lang(self, text):
        global LANG
        LANG = "ko" if text == "한국어" else "en"
        self.settings["lang"] = LANG
        self.save()
        if self.parent():
            self.parent().update_ui_texts()

    def change_color(self, key):
        color = QColorDialog.getColor()
        if color.isValid():
            self.settings[key] = color.name()
            self.buttons[key].setStyleSheet(f"background-color: {color.name()};")
            self.save()
            if self.parent(): self.parent().refresh_all_keys()


class ShortcutEditDialog(QDialog):
    def __init__(self, key_id, shortcuts_data, preset_mod=None, preset_desc=None, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"{tr('edit_title')}: {key_id.upper()}")
        self.resize(350, 450)
        self.key_id = key_id.lower().strip()
        self.shortcuts_data = shortcuts_data.copy()
        self.capture_requested = False
        self.selected_combo = None

        self.layout = QVBoxLayout(self)

        self.layout.addWidget(QLabel(tr("saved_list")))
        self.list_widget = QListWidget()
        self.list_widget.itemClicked.connect(self.on_item_clicked)
        self.layout.addWidget(self.list_widget)

        form_layout = QFormLayout()
        self.mod_input = QLineEdit(preset_mod if preset_mod else "")
        self.mod_input.setReadOnly(True)
        self.mod_input.setPlaceholderText(tr("other_mod"))

        mod_btn_layout = QHBoxLayout()
        self.btn_capture = QPushButton(tr("assign_key"))
        self.btn_capture.setAutoDefault(False)
        self.btn_capture.clicked.connect(self.request_capture)
        self.btn_clear_mod = QPushButton(tr("clear_mod"))
        self.btn_clear_mod.setAutoDefault(False)
        self.btn_clear_mod.clicked.connect(self.mod_input.clear)

        mod_btn_layout.addWidget(self.btn_capture)
        mod_btn_layout.addWidget(self.btn_clear_mod)

        mod_layout = QHBoxLayout()
        mod_layout.addWidget(self.mod_input)
        mod_layout.addLayout(mod_btn_layout)

        self.desc_input = QLineEdit(preset_desc if preset_desc else "")

        form_layout.addRow(tr("mod_label"), mod_layout)
        form_layout.addRow(tr("desc_label"), self.desc_input)
        self.layout.addLayout(form_layout)

        btn_layout = QHBoxLayout()
        self.btn_add_update = QPushButton(tr("add_update"))
        self.btn_add_update.setAutoDefault(False)
        self.btn_add_update.clicked.connect(self.add_or_update)
        self.btn_del = QPushButton(tr("del_select"))
        self.btn_del.setAutoDefault(False)
        self.btn_del.clicked.connect(self.delete_selected)

        btn_layout.addWidget(self.btn_add_update)
        btn_layout.addWidget(self.btn_del)
        self.layout.addLayout(btn_layout)

        self.btn_close = QPushButton(tr("done_close"))
        self.btn_close.setDefault(True)
        self.btn_close.clicked.connect(self.accept_and_save)
        self.layout.addWidget(self.btn_close)

        self.refresh_list()

    def keyPressEvent(self, event):
        # 키 추가를 취소한 Esc를 계속 누르고 있어도 다시 열린 창이 닫히지 않게 한다.
        if event.isAutoRepeat() and event.key() in (Qt.Key.Key_Escape, Qt.Key.Key_Return, Qt.Key.Key_Enter):
            return
        super().keyPressEvent(event)

    def refresh_list(self):
        self.list_widget.clear()
        for dict_key, info in self.shortcuts_data.items():
            keys_in_combo = split_combo(dict_key)
            if self.key_id in keys_in_combo:
                desc = info.get("desc", "")
                display_text = f"[{combo_text(dict_key)}] {desc}"
                item = QListWidgetItem(display_text)
                item.setData(Qt.ItemDataRole.UserRole, dict_key)
                self.list_widget.addItem(item)

    def on_item_clicked(self, item):
        dict_key = item.data(Qt.ItemDataRole.UserRole)
        info = self.shortcuts_data.get(dict_key, {})
        keys_in_combo = split_combo(dict_key)
        other_keys = [k for k in keys_in_combo if k != self.key_id]

        self.selected_combo = dict_key
        self.mod_input.setText(join_combo(other_keys))
        self.desc_input.setText(info.get("desc", ""))

    def store_input(self):
        """입력한 조합을 목록에 넣는다. 덮어쓰기를 거절하면 False를 돌려준다."""
        desc = self.desc_input.text().strip()
        dict_key = join_combo([self.key_id] + split_combo(self.mod_input.text()))
        # 직접 만든 프로필은 키 순서가 다를 수 있으므로, 같은 조합이 있으면 그 이름을 쓴다.
        keys = set(split_combo(dict_key))
        dict_key = next((k for k in self.shortcuts_data if set(split_combo(k)) == keys), dict_key)
        old_desc = self.shortcuts_data.get(dict_key, {}).get("desc", "")
        # 목록에서 골라 고치는 중인 조합은 묻지 않는다.
        if old_desc and old_desc != desc and dict_key != self.selected_combo:
            reply = QMessageBox.question(self, tr("warn"),
                                         tr("overwrite_shortcut").format(combo_text(dict_key), old_desc),
                                         QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
            if reply != QMessageBox.StandardButton.Yes:
                return False
        self.shortcuts_data[dict_key] = {**self.shortcuts_data.get(dict_key, {}), "desc": desc}
        return True

    def clear_input(self):
        self.selected_combo = None
        self.mod_input.clear()
        self.desc_input.clear()

    def add_or_update(self):
        if not self.desc_input.text().strip():
            QMessageBox.warning(self, tr("warn"), tr("warn_msg2"))
            return
        if self.store_input():
            self.refresh_list()
            self.clear_input()

    def delete_selected(self):
        item = self.list_widget.currentItem()
        if item:
            dict_key = item.data(Qt.ItemDataRole.UserRole)
            if dict_key in self.shortcuts_data:
                del self.shortcuts_data[dict_key]
            self.refresh_list()
            self.clear_input()

    def accept_and_save(self):
        if self.desc_input.text().strip() and not self.store_input():
            return
        self.accept()

    def request_capture(self):
        self.capture_requested = True
        self.reject()


class ProfileManagerDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr("manage_profile"))
        self.resize(300, 200)
        self.layout = QVBoxLayout(self)
        self.combo = QComboBox()
        self.refresh_combo()
        self.layout.addWidget(self.combo)
        for text_key, func in [("new", self.new_profile), ("delete", self.del_profile),
                               ("load", self.load_profile_external), ("export", self.export_profile)]:
            btn = QPushButton(tr(text_key))
            btn.clicked.connect(func)
            self.layout.addWidget(btn)

    def refresh_combo(self, select=None, reload_profile=None):
        app = self.parent()
        select = select or self.combo.currentData() or (app and app.loaded_profile)
        self.combo.clear()
        for name in profile_manager.get_profiles():
            self.combo.addItem(name, name)
        if not self.combo.count():
            self.combo.addItem(tr("no_profile"))
        self.combo.setCurrentIndex(max(self.combo.findData(select), 0))
        if app: app.refresh_profile_combo(reload_profile)

    def show_error(self, key, detail):
        QMessageBox.warning(self, tr("warn"), tr(key).format(detail))

    def new_profile(self):
        text, ok = QInputDialog.getText(self, tr("new"), tr("enter_name"))
        name = text.strip()
        if not ok or not name:
            return
        if not profile_manager.is_valid_name(name):
            self.show_error("bad_name", name)
            return
        try:
            if not profile_manager.create_profile(name):
                self.show_error("profile_exists", name)
                return
        except OSError as e:
            self.show_error("file_error", e)
            return
        self.refresh_combo(select=name)

    def del_profile(self):
        target = self.combo.currentData()
        if target and QMessageBox.question(self, tr("delete"), tr("del_confirm").format(target),
                                           QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No) == QMessageBox.StandardButton.Yes:
            try:
                profile_manager.delete_profile(target)
            except OSError as e:
                self.show_error("file_error", e)
                return
            app = self.parent()
            if app and app.loaded_profile == target:
                app.clear_modified()
            self.refresh_combo()

    def load_profile_external(self):
        fname, _ = QFileDialog.getOpenFileName(self, tr("load"), '', 'JSON Files (*.json)')
        if not fname:
            return
        try:
            data = profile_manager.read_profile(fname)
        except (OSError, ValueError):
            self.show_error("bad_profile", fname)
            return
        name = os.path.splitext(os.path.basename(fname))[0]
        # Windows는 파일 이름의 대소문자를 구분하지 않으므로 이미 있는 이름을 그대로 쓴다.
        name = next((p for p in profile_manager.get_profiles()
                     if os.path.normcase(p) == os.path.normcase(name)), name)
        dest = profile_manager.profile_path(name)
        if os.path.exists(dest):
            if os.path.samefile(fname, dest):
                return
            if QMessageBox.question(self, tr("load"), tr("overwrite_profile").format(name),
                                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No) != QMessageBox.StandardButton.Yes:
                return
        try:
            profile_manager.write_profile(dest, data)
        except OSError as e:
            self.show_error("file_error", e)
            return
        self.refresh_combo(select=name, reload_profile=name)

    def export_profile(self):
        target = self.combo.currentData()
        if not target:
            return
        fname, _ = QFileDialog.getSaveFileName(self, tr("export"), f'{target}.json', 'JSON Files (*.json)')
        if not fname:
            return
        app = self.parent()
        try:
            # 열려 있는 프로필은 아직 저장하지 않은 수정까지 내보낸다.
            if app and app.loaded_profile == target:
                data = app.current_profile_data
            else:
                data = profile_manager.read_profile(profile_manager.profile_path(target))
            profile_manager.write_profile(fname, data)
        except OSError as e:
            self.show_error("file_error", e)
        except ValueError:
            self.show_error("bad_profile", target)


class KeyboardApp(QWidget):
    capture_completed = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        self.resize(1100, 450)
        os.makedirs(LAYOUT_DIR, exist_ok=True)
        self.settings = global_settings
        self.main_layout = QVBoxLayout(self)
        self.control_layout = QHBoxLayout()
        self.current_profile_data = {"shortcuts": {}}
        self.loaded_profile = None  # current_profile_data가 어느 프로필의 것인지
        self.pressed_keys = set()
        self.buttons = []
        self.is_modified = False

        self.is_capturing = False
        self.capture_target_key = ""
        self.capture_temp_desc = ""
        self.capture_temp_mod = ""
        self.capture_completed.connect(self.finish_capture)

        self.layout_combo = QComboBox()
        self.load_combo_items(self.layout_combo, LAYOUT_DIR)
        self.layout_combo.currentTextChanged.connect(self.draw_keyboard)
        self.control_layout.addWidget(self.layout_combo)

        self.profile_combo = QComboBox()
        self.profile_combo.currentIndexChanged.connect(self.on_profile_selected)
        self.control_layout.addWidget(self.profile_combo)

        self.btn_manage = QPushButton()
        self.btn_manage.clicked.connect(lambda: ProfileManagerDialog(self).exec())
        self.control_layout.addWidget(self.btn_manage)

        self.btn_settings = QPushButton()
        self.btn_settings.clicked.connect(lambda: SettingsDialog(self.settings, self).exec())
        self.control_layout.addWidget(self.btn_settings)
        self.main_layout.addLayout(self.control_layout)

        self.keyboard_area = QWidget()
        self.keyboard_area.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.main_layout.addWidget(self.keyboard_area)

        bottom_layout = QHBoxLayout()
        self.description_label = QLabel()
        self.description_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.description_label.setWordWrap(True)
        self.description_label.setMinimumHeight(50)
        self.description_label.setMaximumHeight(65)
        self.description_label.setStyleSheet(
            "QLabel { font-size: 14px; padding: 10px; border: 1px solid #bdc3c7; border-radius: 5px; background-color: #ffffff; color: #2c3e50; }")
        bottom_layout.addWidget(self.description_label, stretch=1)

        self.btn_global_save = QPushButton()
        self.btn_global_save.setEnabled(False)
        self.btn_global_save.setMinimumHeight(50)
        self.btn_global_save.clicked.connect(self.save_profile_data)
        bottom_layout.addWidget(self.btn_global_save)

        self.main_layout.addLayout(bottom_layout)

        self.refresh_profile_combo()
        self.update_ui_texts()
        self.draw_keyboard()

        self.listener_thread = KeyListenerThread()
        self.listener_thread.key_pressed.connect(self.highlight_key)
        self.listener_thread.key_released.connect(self.unhighlight_key)
        self.listener_thread.start()

    def update_ui_texts(self):
        self.setWindowTitle(tr("title"))
        self.btn_manage.setText(tr("manage_profile"))
        self.btn_settings.setText(tr("color_setting"))
        self.description_label.setText(tr("default_desc"))
        self.btn_global_save.setText(tr("save_btn"))
        if self.profile_combo.currentData() is None:
            self.profile_combo.setItemText(0, tr("no_profile"))

    def mark_as_modified(self):
        self.is_modified = True
        self.btn_global_save.setEnabled(True)

    def clear_modified(self):
        self.is_modified = False
        self.btn_global_save.setEnabled(False)

    def save_profile_data(self):
        """열려 있는 프로필을 저장한다. 실패하면 False를 돌려준다."""
        if not self.loaded_profile:
            return False
        try:
            profile_manager.write_profile(profile_manager.profile_path(self.loaded_profile), self.current_profile_data)
        except (OSError, ValueError) as e:
            QMessageBox.warning(self, tr("warn"), tr("file_error").format(e))
            return False
        self.clear_modified()
        return True

    def confirm_unsaved(self, message):
        """저장하지 않은 수정이 있으면 묻는다. 계속 진행해도 되면 True를 돌려준다."""
        if not self.is_modified:
            return True
        reply = QMessageBox.question(self, tr("save_confirm"), message,
                                     QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No | QMessageBox.StandardButton.Cancel)
        if reply == QMessageBox.StandardButton.Yes:
            return self.save_profile_data()
        return reply == QMessageBox.StandardButton.No

    def closeEvent(self, event):
        if self.confirm_unsaved(tr("unsaved_msg")):
            self.listener_thread.stop()
            event.accept()
        else:
            event.ignore()

    def select_profile(self, name):
        """신호를 보내지 않고 콤보 상자의 선택만 바꾼다."""
        self.profile_combo.blockSignals(True)
        self.profile_combo.setCurrentIndex(max(self.profile_combo.findData(name), 0))
        self.profile_combo.blockSignals(False)

    def on_profile_selected(self):
        if self.profile_combo.currentData() == self.loaded_profile:
            return
        if self.confirm_unsaved(tr("modified_msg")):
            self.load_current_profile()
        else:
            self.select_profile(self.loaded_profile)

    def cancel_capture(self):
        if self.is_capturing:
            self.is_capturing = False
            self.description_label.setText(tr("default_desc"))

    def load_current_profile(self):
        self.cancel_capture()
        self.clear_modified()
        self.current_profile_data = {"shortcuts": {}}
        self.loaded_profile = None

        name = self.profile_combo.currentData()
        if name:
            try:
                self.current_profile_data = profile_manager.read_profile(profile_manager.profile_path(name))
                self.loaded_profile = name
            except (OSError, ValueError):
                QMessageBox.warning(self, tr("warn"), tr("bad_profile").format(name))

        self.apply_profile_colors()

    def apply_profile_colors(self):
        shortcuts = self.current_profile_data.get("shortcuts", {})
        for btn in self.buttons:
            is_saved = False
            for dict_key in shortcuts.keys():
                parts = split_combo(dict_key)
                if len(parts) == 1 and self.is_key_match(parts[0], btn):
                    is_saved = True
                    break
            btn.state = "saved" if is_saved else "base"
        self.update_keyboard_visuals()

    def refresh_all_keys(self):
        self.apply_profile_colors()

    def load_combo_items(self, combo, folder):
        combo.clear()
        files = [f for f in os.listdir(folder) if f.endswith('.json')]
        combo.addItems(files) if files else combo.addItem(tr("no_file"))

    def refresh_profile_combo(self, reload_profile=None):
        """목록을 다시 읽는다. 열려 있던 프로필은 그대로 두고, 없어졌거나 파일이 바뀌었을 때만 새로 읽는다."""
        self.profile_combo.blockSignals(True)
        self.profile_combo.clear()
        names = profile_manager.get_profiles()
        # 수정 중인 프로필의 파일이 밖에서 없어졌으면, 다시 저장할 수 있게 목록에 남긴다.
        if self.is_modified and self.loaded_profile not in names:
            names.append(self.loaded_profile)
        for name in names:
            self.profile_combo.addItem(name, name)
        if not self.profile_combo.count():
            self.profile_combo.addItem(tr("no_profile"))
        self.profile_combo.blockSignals(False)

        self.select_profile(self.loaded_profile)
        if (self.loaded_profile is None or self.loaded_profile == reload_profile
                or self.profile_combo.currentData() != self.loaded_profile):
            self.load_current_profile()

    def handle_left_click(self, key_id):
        if self.is_capturing:
            self.capture_completed.emit(key_id)

    def finish_capture(self, k_str):
        if self.is_capturing:
            self.is_capturing = False
            keys = split_combo(self.capture_temp_mod)
            if k_str != "esc":
                new_key = base_key(k_str)
                if new_key != self.capture_target_key:
                    keys.append(new_key)
            self.description_label.setText(tr("default_desc"))
            self.open_edit_dialog(self.capture_target_key, self.capture_temp_desc, join_combo(keys))

    @staticmethod
    def parse_layout(rows):
        """배열 파일의 내용을 (이름, x, y, 너비, 높이) 목록으로 바꾼다."""
        keys = []
        y = 0.0
        for row in rows:
            x, w, h = 0.0, 1.0, 1.0
            for item in row:
                if isinstance(item, dict):
                    x += float(item.get("x", 0.0))
                    y += float(item.get("y", 0.0))
                    w, h = float(item.get("w", 1.0)), float(item.get("h", 1.0))
                elif isinstance(item, str):
                    keys.append((item, x, y, w, h))
                    x += w
                    w, h = 1.0, 1.0
            y += 1.0
        return keys

    def draw_keyboard(self):
        for child in self.keyboard_area.children():
            if isinstance(child, QPushButton): child.deleteLater()
        self.buttons.clear()
        selected_file = self.layout_combo.currentText()
        if not selected_file or selected_file == tr("no_file"): return
        try:
            with open(os.path.join(LAYOUT_DIR, selected_file), 'r', encoding='utf-8-sig') as f:
                keys = self.parse_layout(json.load(f))
        except (OSError, ValueError, TypeError, AttributeError):
            QMessageBox.warning(self, tr("warn"), tr("bad_layout").format(selected_file))
            return

        for label, x, y, w, h in keys:
            btn = KeyButton(label, x, y, w, h, self.settings, self.keyboard_area)
            btn.assigned_id = btn.label_id
            btn.show()
            btn.right_clicked.connect(self.open_edit_dialog)
            btn.left_clicked.connect(self.handle_left_click)
            self.buttons.append(btn)

        for modifier in ['ctrl', 'shift', 'alt', 'win']:
            mod_btns = [b for b in self.buttons if b.label_id == modifier]
            if len(mod_btns) > 1:
                mod_btns.sort(key=lambda b: b.x())
                mod_btns[0].assigned_id = f"{modifier}_l"
                mod_btns[-1].assigned_id = f"{modifier}_r"

        self.apply_profile_colors()

    def normalize_key(self, k_str):
        k_str = k_str.lower().strip()
        mapping = {
            "caps_lock": "caps lock",
            "page_up": "pgup",
            "page_down": "pgdn",
            "insert": "ins",
            "delete": "del",
            "print_screen": "prtsc",
            "scroll_lock": "scrlk",
            "cmd": "win_l",
            "cmd_r": "win_r",
            "shift": "shift_l",
            "alt_gr": "alt_r"
        }
        return mapping.get(k_str, k_str)

    def update_keyboard_visuals(self):
        for btn in self.buttons:
            btn.update_style()

        active = {base_key(k) for k in self.pressed_keys}
        # Ctrl+Shift를 누르고 있으면 둘 다 들어간 조합만 보여 준다.
        held = active & set(MODIFIERS) or active
        targets = set()
        for dict_key in self.current_profile_data["shortcuts"]:
            keys = set(split_combo(dict_key))
            if len(keys) > 1 and (held <= keys if held & set(MODIFIERS) else held & keys):
                targets |= keys - active

        for btn in self.buttons:
            if any(self.is_key_match(target, btn) for target in targets):
                btn.set_multi_style()

        for pressed in self.pressed_keys:
            for btn in self.buttons:
                if self.is_key_match(pressed, btn):
                    btn.set_pressed_style()

    def highlight_key(self, key_str):
        k_str = self.normalize_key(key_str)

        if self.is_capturing:
            self.capture_completed.emit(k_str)
            return

        # 잠금 화면(Win+L)처럼 키를 뗀 신호를 못 받은 경우, 눌린 채 남은 키를 지운다.
        if any(not is_modifier_down(k) for k in self.pressed_keys if k != k_str):
            self.pressed_keys.clear()

        if k_str in self.pressed_keys:
            return
        self.pressed_keys.add(k_str)

        self.update_keyboard_visuals()

        shortcuts = self.current_profile_data.get("shortcuts", {})
        active_bases = {base_key(k) for k in self.pressed_keys}

        best_match_desc = ""
        best_match_len = 0
        best_match_display = ""

        for dict_key, info in shortcuts.items():
            keys_in_combo = split_combo(dict_key)

            if all(k in active_bases for k in keys_in_combo):
                if len(keys_in_combo) > best_match_len:
                    best_match_len = len(keys_in_combo)
                    best_match_desc = info.get("desc", "")
                    best_match_display = f"[{combo_text(dict_key)}] {best_match_desc}"

        if best_match_display:
            self.description_label.setText(best_match_display)
        else:
            self.description_label.setText(tr("default_desc"))

    def unhighlight_key(self, key_str):
        k_str = self.normalize_key(key_str)
        self.pressed_keys.discard(k_str)
        self.update_keyboard_visuals()

    def is_key_match(self, input_key, btn):
        b_id = getattr(btn, 'assigned_id', btn.label_id).lower().strip()
        l_id = btn.label_id.lower().strip()

        if input_key == b_id: return True
        if input_key == l_id: return True
        if '\n' in l_id and input_key in l_id.split('\n'): return True
        if b_id == l_id and '_' in input_key:
            base = input_key.split('_')[0]
            if base in ['ctrl', 'alt', 'shift', 'win'] and l_id == base:
                return True
        return False

    def open_edit_dialog(self, key_id, preset_desc=None, preset_mod=None):
        if self.is_capturing: return

        if not self.loaded_profile:
            QMessageBox.warning(self, tr("warn"), tr("warn_msg1"))
            return

        dialog = ShortcutEditDialog(key_id, self.current_profile_data["shortcuts"], preset_mod, preset_desc, self)
        dialog.exec()

        # 창을 어떻게 닫았든 목록에서 추가하거나 지운 것은 남긴다.
        if dialog.shortcuts_data != self.current_profile_data["shortcuts"]:
            self.current_profile_data["shortcuts"] = dialog.shortcuts_data
            self.mark_as_modified()
            self.apply_profile_colors()

        if dialog.capture_requested:
            self.is_capturing = True
            self.capture_target_key = key_id
            self.capture_temp_desc = dialog.desc_input.text()
            self.capture_temp_mod = dialog.mod_input.text()
            self.description_label.setText(tr("capture_msg"))


if __name__ == '__main__':
    app = QApplication(sys.argv)
    ex = KeyboardApp()
    ex.show()
    sys.exit(app.exec())
