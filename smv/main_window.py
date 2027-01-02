"""메인 창."""
from pathlib import Path

from PyQt6.QtCore import QEvent, Qt, QTimer, QUrl
from PyQt6.QtGui import QAction, QCursor, QDesktopServices, QKeySequence
from PyQt6.QtWidgets import (QApplication, QComboBox, QFileDialog, QFrame, QHBoxLayout, QLabel, QLineEdit,
                             QListWidget, QMainWindow, QMenu, QMessageBox, QPushButton, QSplitter, QStackedWidget,
                             QToolButton, QVBoxLayout, QWidget)

from . import i18n, keys, theme, winapi
from .dialogs import NoteDialog, ProfileDialog, SettingsDialog, plain
from .i18n import tr
from .keyboard_view import KeyboardView
from .store import is_valid_name, read_profile, write_json
from .widgets import COMBO, fill_list, note_text, status_text


class ProfileBox(QComboBox):
    """목록을 펼쳐서 골랐는지, 닫힌 채로 화살표나 휠로 바꿨는지 기억한다."""
    popup_used = False

    def showPopup(self):
        self.popup_used = True
        super().showPopup()

    def keyPressEvent(self, event):
        self.popup_used = False
        super().keyPressEvent(event)

    def wheelEvent(self, event):
        self.popup_used = False
        super().wheelEvent(event)


class MainWindow(QMainWindow):
    def __init__(self, controller):
        super().__init__()
        self.c = controller
        self.quitting = False
        self.on_hide_to_tray = lambda: False     # 트레이가 있으면 앱이 바꿔 넣는다.
        self.on_quit = QApplication.quit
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
        self.profiles = ProfileBox()
        self.profiles.setAccessibleName(tr("profile_menu"))
        self.profiles.setMinimumWidth(170)
        # 처음 켰을 때나 클릭한 뒤에 누른 글자로 프로필이 바뀌지 않게 한다.
        self.profiles.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.profiles.activated.connect(self.choose_profile)
        bar.addWidget(self.profiles)
        self.menu_button = QToolButton()
        self.menu_button.setText(tr("manage"))
        self.menu_button.setToolTip(tr("profile_menu"))
        self.menu_button.setAccessibleName(f"{tr('manage')}: {tr('profile_menu')}")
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
        menu.addSeparator()
        menu.addAction(tr("quit"), lambda: self.on_quit())
        self.menu_button.setMenu(menu)
        bar.addWidget(self.menu_button)
        self.search = QLineEdit()
        self.search.setPlaceholderText(tr("search"))
        self.search.setAccessibleName(tr("search"))
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self.refresh_list)
        self.search.installEventFilter(self)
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
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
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
        self.link_button = QPushButton(tr("link_app") + " ▾")
        self.link_button.setAccessibleName(tr("link_app"))
        self.link_menu = QMenu(self.link_button)
        self.link_menu.aboutToShow.connect(self.fill_link_menu)
        self.link_button.setMenu(self.link_menu)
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
        shortcut("Ctrl+Z", self.undo_recent)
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
            # 아래 줄에 버튼이 생기고 사라질 때 키보드 크기가 바뀌지 않게 한다.
            self.undo_button.ensurePolished()
            self.row_height = self.undo_button.sizeHint().height()
            self.status.setMinimumHeight(self.row_height)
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
        self.refresh_card()
        self.refresh_list()

    def blocked(self):
        """지금 키를 읽지 못하는 이유. 관리자 권한 앱을 쓰다가도 이 창에서는 읽을 수 있다."""
        return "" if self.c.reading() and self.c.own_window_active() else status_text(self.c)

    def refresh_card(self):
        blocked = self.blocked()
        self.note.setText(blocked or note_text(self.c) or tr("start_hint" if self.c.profile else "no_profile"))
        self.edit_button.setVisible(bool(self.c.last_combo and self.c.profile and not blocked))
        self.edit_button.setText(tr("edit") if self.c.last_combo in self.c.shortcuts else tr("add"))

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.Type.ActivationChange and self.c.app_elevated:
            self.refresh_status()

    def refresh_list(self):
        fill_list(self.list, self.c, self.search.text())
        held = self.c.active() & set(keys.MODIFIERS)
        if not self.c.profile:
            text = tr("empty_no_profile")
        elif not self.c.shortcuts:
            text = tr("empty")
        elif held and not self.search.text().strip():
            text = tr("none_with", keys.combo_text(keys.join_combo(held), i18n.lang()))
        else:
            text = tr("not_found")
        self.empty.setText(text)
        self.stack.setCurrentWidget(self.list if self.list.count() else self.empty)

    def refresh_status(self):
        self.pause_button.setText(tr("resume") if self.c.paused else tr("pause"))
        problem = status_text(self.c)
        unlinked = bool(self.c.app) and not self.c.app_linked
        if self.blocked():
            # 이유는 위쪽에 크게 나오므로 여기에는 할 수 있는 일을 적는다.
            off_here = not self.c.paused and not self.c.data["metadata"]["detect_keys"]
            problem = tr("off_hint_profile" if off_here else "off_hint")
        text = problem or (tr("status_unlinked" if unlinked else "status_app", self.c.app) if self.c.app else "")
        self.status.setText("\n".join(filter(None, (text, self.hotkey_problem()))))
        hotkey = self.c.working_hotkey()
        self.guide_button.setToolTip(tr("guide_tip", hotkey).replace(" ()", ""))
        self.show_button(self.link_button, unlinked and not problem and self.toast.isHidden())
        self.refresh_card()

    def hotkey_problem(self):
        """다른 프로그램이 이미 써서 등록하지 못한 전역 단축키 안내"""
        failed = [keys.combo_text(self.c.settings[k], i18n.lang()) for k in sorted(self.c.failed_hotkeys)]
        return tr("hotkey_failed", ", ".join(failed)) if failed and winapi.IS_WINDOWS else ""

    def show_button(self, button, visible):
        # 초점이 있는 버튼이 사라지면 초점이 프로필 목록으로 가서, 다음에 누른 글자로 프로필이 바뀐다.
        if not visible and button.hasFocus():
            self.keyboard.setFocus()
        button.setVisible(visible)

    def show_message(self, message, can_undo):
        key, _, value = message.partition("|")
        if key in ("saved", "deleted"):
            values = [keys.combo_text(value, i18n.lang())]
        elif key == "undone":
            name, _, combos = value.partition("|")
            values = [name, ", ".join(keys.combo_text(c, i18n.lang()) for c in combos.split("\n"))]
        else:
            values = value.split("|") if value else []
        if self.toast.isHidden():
            # 알림은 아래 줄 전체를 잠깐 쓴다. 줄 높이를 그대로 두어 키보드 크기가 바뀌지 않게 한다.
            self.toast.setMinimumHeight(max(self.row_height, self.status.height() if self.isVisible() else 0))
            self.status.hide()
            self.show_button(self.link_button, False)
        self.toast.setText(tr(key, *values))
        self.toast.show()
        self.show_button(self.undo_button, can_undo)
        self.toast_timer.start()

    def hide_toast(self):
        self.toast.hide()
        self.show_button(self.undo_button, False)
        self.status.show()
        self.refresh_status()

    def show_error(self, key, detail):
        QMessageBox.warning(QApplication.activeModalWidget() or self, tr("app"), tr(key, detail))

    # 단축키로 하는 일
    def eventFilter(self, target, event):
        # 찾기 칸에 되돌릴 글자가 없으면 Ctrl+Z를 메모 되돌리기에 쓴다.
        if (target is self.search and event.type() == QEvent.Type.ShortcutOverride
                and event.matches(QKeySequence.StandardKey.Undo)
                and not self.undo_button.isHidden() and not self.search.isUndoAvailable()):
            event.ignore()
            return True
        return super().eventFilter(target, event)

    def undo_recent(self):
        """되돌리기 버튼이 보일 때만 되돌린다. 키를 시험 삼아 누르다가 예전 메모를 잃지 않게 한다."""
        if not self.undo_button.isHidden():
            self.c.undo()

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
    def on_key_clicked(self, key_id, also=""):
        if key_id in keys.MODIFIERS:
            # 오른쪽 Alt에 그린 한/영 메모처럼, 대신 보여 주는 메모가 있으면 고르게 한다.
            notes = [c for c in keys.search(self.c.shortcuts, "") if also and also in keys.split_combo(c)]
            if notes and not self.c.active():
                self.key_menu(key_id, notes).exec(QCursor.pos())
            else:
                self.c.toggle_virtual(key_id)
            return
        combo = keys.join_combo({m for m in self.c.active() if m in keys.MODIFIERS} | {key_id})
        others = [] if combo != key_id or combo in self.c.shortcuts else [
            c for c in keys.search(self.c.shortcuts, "") if key_id in keys.split_combo(c)]
        if others:
            self.key_menu(key_id, others).exec(QCursor.pos())
        else:
            self.edit_note(combo)

    def key_menu(self, key_id, combos):
        """점이 있는 키를 클릭했을 때: 그 키가 든 메모를 고르거나 새로 추가한다."""
        menu = QMenu(self)
        menu.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        for combo in combos:
            text = f"{keys.combo_text(combo, i18n.lang())}   {self.c.shortcuts[combo].get('desc', '')}"
            menu.addAction(plain(text), lambda c=combo: self.edit_note(c))
        menu.addSeparator()
        name = keys.key_text(key_id, i18n.lang())
        if key_id in keys.MODIFIERS:
            menu.addAction(plain(tr("mod_notes", name)), lambda: self.c.toggle_virtual(key_id))
        else:
            menu.addAction(plain(tr("key_add", name)), lambda: self.edit_note(key_id))
        return menu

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
        if self.profiles.popup_used:
            self.keyboard.setFocus()

    def fill_link_menu(self):
        """연결된 프로필이 없는 앱: 새로 만들거나 이미 있는 프로필에 연결한다."""
        app = self.c.app
        self.link_menu.clear()
        self.link_menu.addAction(tr("new_profile"), lambda: self.edit_profile(None, app))
        self.link_menu.addSeparator()
        for name in self.c.store.names():
            self.link_menu.addAction(tr("link_to", plain(name)), lambda n=name: self.c.link_apps(n, [app]))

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
