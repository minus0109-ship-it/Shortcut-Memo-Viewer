"""메인 창."""
from pathlib import Path

from PyQt6.QtCore import Qt, QTimer, QUrl
from PyQt6.QtGui import QAction, QDesktopServices, QKeySequence
from PyQt6.QtWidgets import (QApplication, QComboBox, QFileDialog, QFrame, QHBoxLayout, QLabel, QLineEdit,
                             QListWidget, QMainWindow, QMenu, QMessageBox, QPushButton, QSplitter, QStackedWidget,
                             QToolButton, QVBoxLayout, QWidget)

from . import i18n, keys, theme, winapi
from .dialogs import NoteDialog, ProfileDialog, SettingsDialog
from .i18n import tr
from .keyboard_view import KeyboardView
from .store import is_valid_name, read_profile, write_json
from .widgets import COMBO, fill_list, note_text, status_text


class MainWindow(QMainWindow):
    def __init__(self, controller):
        super().__init__()
        self.c = controller
        self.quitting = False
        self.on_hide_to_tray = lambda: False     # 트레이가 있으면 앱이 바꿔 넣는다.
        self.setWindowTitle(tr("app"))
        self.setAcceptDrops(True)
        self.build()
        size = controller.settings["window_size"]
        self.resize(*(size or (1180, 680)))

        controller.keys_changed.connect(self.refresh_notes)
        controller.profile_changed.connect(self.refresh)
        controller.profiles_changed.connect(self.refresh_profiles)
        controller.settings_changed.connect(self.apply_settings)
        controller.status_changed.connect(self.refresh_status)
        controller.message.connect(self.show_message)
        controller.error.connect(self.show_error)
        controller.own_window_active = self.isActiveWindow
        controller.typing_here = lambda: isinstance(QApplication.focusWidget(), QLineEdit)
        self.apply_settings()
        self.refresh_profiles()
        self.refresh()

    # 화면 만들기
    def build(self):
        page = QWidget()
        page.setObjectName("page")
        self.setCentralWidget(page)
        box = QVBoxLayout(page)
        box.setContentsMargins(16, 14, 16, 14)
        box.setSpacing(12)

        bar = QHBoxLayout()
        bar.setSpacing(8)
        self.profiles = QComboBox()
        self.profiles.setAccessibleName(tr("profile_menu"))
        self.profiles.setMinimumWidth(170)
        # 처음 켰을 때나 클릭한 뒤에 누른 글자로 프로필이 바뀌지 않게 한다.
        self.profiles.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.profiles.activated.connect(self.choose_profile)
        bar.addWidget(self.profiles)
        self.menu_button = QToolButton()
        self.menu_button.setText(tr("manage"))
        self.menu_button.setToolTip(tr("profile_menu"))
        self.menu_button.setAccessibleName(tr("profile_menu"))
        self.menu_button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        menu = QMenu(self.menu_button)
        menu.addAction(tr("new_profile"), lambda: self.edit_profile(None))
        self.profile_actions = [menu.addAction(tr("profile_options"), lambda: self.edit_profile(self.c.profile))]
        menu.addSeparator()
        menu.addAction(tr("import"), self.ask_import)
        self.profile_actions.append(menu.addAction(tr("export"), self.export_profile))
        menu.addAction(tr("open_folder"), self.open_folder)
        menu.addSeparator()
        self.profile_actions.append(menu.addAction(tr("delete_profile"), self.delete_profile))
        self.menu_button.setMenu(menu)
        bar.addWidget(self.menu_button)
        self.search = QLineEdit()
        self.search.setPlaceholderText(tr("search"))
        self.search.setAccessibleName(tr("search"))
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self.refresh_list)
        bar.addWidget(self.search, 1)
        self.add_button = QPushButton("+ " + tr("add"))
        self.add_button.setObjectName("primary")
        self.add_button.setToolTip(tr("add_tip"))
        self.add_button.clicked.connect(lambda: self.add_note())
        bar.addWidget(self.add_button)
        self.guide_button = QPushButton(tr("guide"))
        self.guide_button.clicked.connect(self.c.overlay_requested)
        bar.addWidget(self.guide_button)
        self.pause_button = QPushButton()
        self.pause_button.setToolTip(tr("pause_tip"))
        self.pause_button.clicked.connect(lambda: self.c.set_paused(not self.c.paused))
        bar.addWidget(self.pause_button)
        self.settings_button = QPushButton(tr("settings"))
        self.settings_button.clicked.connect(self.open_settings)
        bar.addWidget(self.settings_button)
        box.addLayout(bar)

        card = QFrame()
        card.setObjectName("card")
        row = QHBoxLayout(card)
        row.setContentsMargins(16, 10, 12, 10)
        self.note = QLabel()
        self.note.setObjectName("title")
        self.note.setTextFormat(Qt.TextFormat.PlainText)
        self.note.setWordWrap(True)
        row.addWidget(self.note, 1)
        self.edit_button = QPushButton(tr("edit"))
        self.edit_button.clicked.connect(lambda: self.edit_note(self.c.last_combo))
        # 버튼이 숨어도 자리를 남겨 키보드가 위아래로 움직이지 않게 한다.
        policy = self.edit_button.sizePolicy()
        policy.setRetainSizeWhenHidden(True)
        self.edit_button.setSizePolicy(policy)
        row.addWidget(self.edit_button)
        box.addWidget(card)

        split = QSplitter(Qt.Orientation.Horizontal)
        split.setChildrenCollapsible(False)
        split.setHandleWidth(12)
        self.keyboard = KeyboardView(self.c)
        self.keyboard.key_clicked.connect(self.on_key_clicked)
        split.addWidget(self.keyboard)
        self.stack = QStackedWidget()
        self.list = QListWidget()
        self.list.setAccessibleName(tr("keys"))
        self.list.setWordWrap(True)
        self.list.setMinimumWidth(230)
        self.list.itemActivated.connect(lambda item: self.edit_note(item.data(COMBO)))
        self.list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.list.customContextMenuRequested.connect(self.list_menu)
        self.stack.addWidget(self.list)
        self.empty = QLabel()
        self.empty.setObjectName("muted")
        self.empty.setWordWrap(True)
        self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.stack.addWidget(self.empty)
        split.addWidget(self.stack)
        split.setStretchFactor(0, 4)
        split.setStretchFactor(1, 1)
        split.setSizes([860, 290])
        box.addWidget(split, 1)

        bottom = QHBoxLayout()
        self.status = QLabel()
        self.status.setObjectName("muted")
        self.status.setWordWrap(True)
        bottom.addWidget(self.status, 1)
        self.link_button = QPushButton(tr("make_profile"))
        self.link_button.clicked.connect(lambda: self.edit_profile(None, self.c.app))
        bottom.addWidget(self.link_button)
        self.toast = QLabel()
        self.toast.setWordWrap(True)
        bottom.addWidget(self.toast, 1)
        self.undo_button = QPushButton(tr("undo"))
        self.undo_button.setToolTip("Ctrl+Z")
        self.undo_button.clicked.connect(self.c.undo)
        bottom.addWidget(self.undo_button)
        box.addLayout(bottom)
        self.toast.hide()
        self.undo_button.hide()
        for button in (self.link_button, self.undo_button):
            button.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.toast_timer = QTimer(self, singleShot=True, interval=8000)
        self.toast_timer.timeout.connect(self.hide_toast)

        def shortcut(sequence, run, owner=self):
            action = QAction(owner)
            action.setShortcut(QKeySequence(sequence))
            if owner is not self:
                action.setShortcutContext(Qt.ShortcutContext.WidgetShortcut)
            action.triggered.connect(lambda: run())
            owner.addAction(action)

        shortcut("Ctrl+F", self.focus_search)
        shortcut("Ctrl+N", self.add_note)
        shortcut("Ctrl+Z", self.c.undo)
        shortcut("Esc", self.escape)
        shortcut("Delete", self.delete_selected, self.list)
        shortcut("Down", self.to_list, self.search)
        shortcut("Return", self.to_list, self.search)
        self.keyboard.setFocus()

    # 새로 그리기
    def apply_settings(self):
        sheet = theme.style_sheet(self.c.settings)
        if sheet != self.styleSheet():
            QApplication.setPalette(theme.palette(self.c.settings))
            self.setStyleSheet(sheet)
        self.refresh_status()

    def refresh(self):
        index = self.profiles.findData(self.c.profile)
        self.profiles.setCurrentIndex(index)
        for action in self.profile_actions:
            action.setEnabled(bool(self.c.profile))
        self.add_button.setEnabled(bool(self.c.profile))
        self.refresh_notes()
        self.refresh_status()

    def refresh_profiles(self):
        self.profiles.clear()
        for name in self.c.store.names():
            self.profiles.addItem(name, name)
        if not self.profiles.count():
            self.profiles.addItem(tr("no_profile"), None)
        self.refresh()

    def refresh_notes(self):
        self.note.setText(note_text(self.c) or tr("start_hint"))
        self.edit_button.setVisible(bool(self.c.last_combo and self.c.profile))
        self.edit_button.setText(tr("edit") if self.c.last_combo in self.c.shortcuts else tr("add"))
        self.refresh_list()

    def refresh_list(self):
        fill_list(self.list, self.c, self.search.text())
        self.empty.setText(tr("not_found") if self.c.shortcuts else tr("empty"))
        self.stack.setCurrentWidget(self.list if self.list.count() else self.empty)

    def refresh_status(self):
        self.pause_button.setText(tr("resume") if self.c.paused else tr("pause"))
        problem = status_text(self.c)
        unlinked = bool(self.c.app) and not self.c.app_linked
        text = problem or (tr("status_unlinked" if unlinked else "status_app", self.c.app) if self.c.app else "")
        failed = [keys.combo_text(self.c.settings[k], i18n.lang()) for k in sorted(self.c.failed_hotkeys)]
        if failed and winapi.IS_WINDOWS:
            text = "\n".join(filter(None, (text, tr("hotkey_failed", ", ".join(failed)))))
        self.status.setText(text)
        hotkey = self.c.working_hotkey()
        self.guide_button.setToolTip(tr("guide_tip", hotkey).replace(" ()", ""))
        self.show_button(self.link_button, unlinked and not problem)

    def show_button(self, button, visible):
        # 초점이 있는 버튼이 사라지면 초점이 프로필 목록으로 가서, 다음에 누른 글자로 프로필이 바뀐다.
        if not visible and button.hasFocus():
            self.keyboard.setFocus()
        button.setVisible(visible)

    def show_message(self, message, can_undo):
        key, _, value = message.partition("|")
        if key in ("saved", "deleted"):
            values = [keys.combo_text(value, i18n.lang())]
        else:
            values = value.split("|") if value else []
        self.toast.setText(tr(key, *values))
        self.toast.show()
        self.show_button(self.undo_button, can_undo)
        self.toast_timer.start()

    def hide_toast(self):
        self.toast.hide()
        self.show_button(self.undo_button, False)

    def show_error(self, key, detail):
        QMessageBox.warning(QApplication.activeModalWidget() or self, tr("app"), tr(key, detail))

    # 단축키로 하는 일
    def focus_search(self):
        self.search.setFocus()
        self.search.selectAll()

    def escape(self):
        if self.search.text():
            self.search.clear()
        elif self.c.virtual:
            self.c.clear_keys()
        elif self.search.hasFocus():
            self.list.setFocus()

    def to_list(self):
        if self.list.count():
            self.list.setFocus()
            if self.list.currentRow() < 0:
                self.list.setCurrentRow(0)

    @staticmethod
    def run(dialog):
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        dialog.exec()

    # 메모
    def on_key_clicked(self, key_id):
        if key_id in keys.MODIFIERS:
            self.c.toggle_virtual(key_id)
            return
        combo = keys.join_combo({m for m in self.c.active() if m in keys.MODIFIERS} | {key_id})
        self.edit_note(combo)

    def add_note(self):
        if self.c.profile:
            self.run(NoteDialog(self.c, parent=self))

    def edit_note(self, combo):
        if self.c.profile and combo:
            self.run(NoteDialog(self.c, combo, combo in self.c.shortcuts, self))
            self.c.clear_keys()

    def delete_selected(self):
        item = self.list.currentItem()
        if item:
            row = self.list.currentRow()
            self.c.delete_note(item.data(COMBO))
            self.list.setCurrentRow(min(row, self.list.count() - 1))

    def list_menu(self, pos):
        item = self.list.itemAt(pos)
        if not item:
            return
        combo = item.data(COMBO)
        menu = QMenu(self)
        menu.addAction(tr("edit"), lambda: self.edit_note(combo))
        pinned = self.c.shortcuts[combo].get("pin")
        menu.addAction(tr("unpin") if pinned else tr("pin"), lambda: self.c.toggle_pin(combo))
        menu.addAction(tr("delete"), lambda: self.c.delete_note(combo))
        menu.exec(self.list.viewport().mapToGlobal(pos))

    # 프로필
    def choose_profile(self):
        self.c.open_profile(self.profiles.currentData())
        self.keyboard.setFocus()

    def edit_profile(self, name, app=""):
        self.run(ProfileDialog(self.c, name, app, self))

    def ask(self, text):
        buttons = QMessageBox.StandardButton
        return QMessageBox.question(self, tr("app"), text, buttons.Yes | buttons.No) == buttons.Yes

    def delete_profile(self):
        name = self.c.profile
        if name and self.ask(tr("ask_delete", name)):
            self.c.delete_profile(name)

    def ask_import(self):
        path, _ = QFileDialog.getOpenFileName(self, tr("import").rstrip("…"), "", "JSON (*.json)")
        if path:
            self.import_profile(path)

    def import_profile(self, path):
        try:
            data = read_profile(path)
        except (OSError, ValueError):
            self.show_error("bad_profile", path)
            return
        name = Path(path).stem.strip()
        if not is_valid_name(name):
            self.show_error("bad_name", name)
            return
        existing = self.c.store.existing_name(name)
        if existing and not self.ask(tr("replace_profile", existing)):
            return
        self.c.import_profile(existing or name, data)

    def export_profile(self):
        name, data = self.c.profile, self.c.data     # 창이 열린 동안 프로필이 바뀔 수 있다.
        path, _ = QFileDialog.getSaveFileName(self, tr("export").rstrip("…"), f"{name}.json", "JSON (*.json)")
        if path:
            try:
                write_json(path, data)
            except (OSError, ValueError) as e:
                self.show_error("file_error", e)

    def open_folder(self):
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.c.store.profiles_dir)))

    def dragEnterEvent(self, event):
        urls = event.mimeData().urls()
        if urls and all(u.isLocalFile() and u.toLocalFile().lower().endswith(".json") for u in urls):
            event.acceptProposedAction()

    def dropEvent(self, event):
        for url in event.mimeData().urls():
            self.import_profile(url.toLocalFile())

    # 창
    def open_settings(self):
        self.run(SettingsDialog(self.c, self))

    def bring_to_front(self):
        self.setWindowState(self.windowState() & ~Qt.WindowState.WindowMinimized)
        self.show()
        self.raise_()
        self.activateWindow()

    def closeEvent(self, event):
        if not self.isMaximized():
            size = [self.width(), self.height()]
            if size != self.c.settings["window_size"]:
                self.c.settings["window_size"] = size
                self.c.save_settings()
        if not self.quitting and self.on_hide_to_tray():
            event.ignore()
            self.hide()
            return
        event.accept()
        if not self.quitting:
            QApplication.quit()
