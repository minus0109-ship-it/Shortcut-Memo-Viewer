"""앱을 시작하고 창과 트레이를 잇는다."""
import hashlib
import sys
import time
import traceback
from datetime import datetime

from PyQt6.QtCore import QLibraryInfo, QLockFile, QTimer, QTranslator
from PyQt6.QtGui import QGuiApplication
from PyQt6.QtNetwork import QLocalServer, QLocalSocket
from PyQt6.QtWidgets import QApplication, QMenu, QMessageBox, QSystemTrayIcon

from . import i18n, theme, winapi
from .controller import Controller
from .i18n import tr
from .main_window import MainWindow
from .overlay import Overlay
from .store import APP_NAME, Store, data_dir


class App:
    translator = None       # Qt가 만드는 문구의 한국어. 하나만 만들어 쓴다.

    def __init__(self, qt, store):
        self.qt = qt
        self.use_language(store.settings["lang"])
        self.c = Controller(store)
        self.language = i18n.lang()
        self.window = self.overlay = None
        self.tray = QSystemTrayIcon() if QSystemTrayIcon.isSystemTrayAvailable() else None
        self.build()
        self.c.add_requested.connect(self.quick_add)
        self.c.status_changed.connect(self.refresh_tray)
        self.c.settings_changed.connect(self.on_settings)
        QGuiApplication.styleHints().colorSchemeChanged.connect(lambda: self.c.settings_changed.emit())
        if self.tray:
            self.tray.activated.connect(self.on_tray)
            self.tray.show()

    def use_language(self, lang):
        """화면 문구와, 확인 창의 예/아니요처럼 Qt가 만드는 문구의 언어를 함께 바꾼다."""
        i18n.set_language(lang)
        if App.translator is None:
            App.translator = QTranslator()
            App.translator.load("qtbase_ko", QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath))
        self.qt.removeTranslator(App.translator)
        if i18n.lang() == "ko":
            self.qt.installTranslator(App.translator)

    def build(self):
        self.window = MainWindow(self.c)
        self.window.on_quit = self.quit
        self.window.on_hide_to_tray = self.hide_to_tray
        self.overlay = Overlay(self.c)
        if self.tray:
            self.menu = QMenu()
            self.menu.addAction(tr("open"), self.show_window)
            self.menu.addAction(tr("guide"), self.c.overlay_requested)
            self.menu.addAction(tr("add"), self.quick_add)
            self.pause_action = self.menu.addAction("", lambda: self.c.set_paused(not self.c.paused))
            self.menu.addSeparator()
            self.menu.addAction(tr("quit"), self.quit)
            self.tray.setContextMenu(self.menu)
        self.refresh_tray()

    def refresh_tray(self):
        if self.tray:
            self.tray.setIcon(theme.app_icon(self.c.paused))
            self.tray.setToolTip(tr("status_paused") if self.c.paused else tr("app"))
            self.pause_action.setText(tr("resume") if self.c.paused else tr("pause"))

    def on_settings(self):
        """언어를 바꾸면 창을 새로 만든다."""
        self.use_language(self.c.settings["lang"])
        if i18n.lang() != self.language:
            self.language = i18n.lang()
            QTimer.singleShot(0, self.rebuild)

    def rebuild(self):
        dialog = self.qt.activeModalWidget()
        if dialog:
            dialog.close()
        old, old_overlay = self.window, self.overlay
        geometry, visible, sticky = old.saveGeometry(), old.isVisible(), old_overlay.sticky
        for widget in (old, old_overlay):
            widget.quitting = True
            widget.hide()
            widget.keyboard.deleteLater()
            widget.deleteLater()
        self.build()
        self.window.restoreGeometry(geometry)
        if visible:
            self.window.show()
        if sticky:
            self.overlay.toggle()
        if dialog:
            QTimer.singleShot(0, self.window.open_settings)

    def start(self, hidden=False):
        winapi.refresh_autostart(APP_NAME)
        self.c.start()
        if not hidden or not self.tray:
            self.window.show()
            for name in sorted(self.c.unreadable):
                QTimer.singleShot(0, lambda n=name: self.window.show_error("bad_profile", n))
        elif self.c.failed_hotkeys and winapi.IS_WINDOWS:
            self.tray.showMessage(tr("app"), self.window.hotkey_problem(), theme.app_icon())

    def show_window(self):
        self.window.bring_to_front()

    def quick_add(self):
        """쓰던 앱의 프로필을 열어 둔 채로 단축키 추가 창을 띄운다."""
        if self.qt.activeModalWidget():
            self.qt.activeModalWidget().activateWindow()
            return
        self.window.bring_to_front()
        self.window.add_note()

    def on_tray(self, reason):
        if reason in (QSystemTrayIcon.ActivationReason.Trigger, QSystemTrayIcon.ActivationReason.DoubleClick):
            self.show_window()

    def hide_to_tray(self):
        if not self.tray or not self.c.settings["close_to_tray"]:
            return False
        if not self.c.settings["tray_notice_shown"]:
            combo = self.c.working_hotkey()
            self.tray.showMessage(tr("app"), tr("tray_notice", combo) if combo else tr("tray_notice_plain"),
                                  theme.app_icon())
            self.c.settings["tray_notice_shown"] = True
            self.c.save_settings()
        return True

    def quit(self):
        self.window.quitting = True
        self.window.close()
        self.qt.quit()

    def stop(self):
        self.c.stop()
        if self.tray:
            self.tray.hide()


def server_name():
    """데이터 폴더가 같은 앱끼리만 서로를 찾는다."""
    return f"{APP_NAME}-{hashlib.sha256(str(data_dir()).lower().encode()).hexdigest()[:16]}"


def lock_or_show():
    """처음 켠 앱이면 잠금을 돌려주고, 이미 켜져 있으면 그 창을 부르고 None을 돌려준다."""
    data_dir().mkdir(parents=True, exist_ok=True)
    lock = QLockFile(str(data_dir() / "app.lock"))
    lock.setStaleLockTime(0)
    if lock.tryLock(0) or lock.error() != QLockFile.LockError.LockFailedError:
        return lock
    for _ in range(20):
        # 먼저 켠 앱이 아직 준비 중일 수 있다.
        if already_running():
            return None
        time.sleep(0.1)
    # 전원이 꺼지면서 잠금 파일이 깨졌을 수 있다. 실행 중인 앱의 파일은 지워지지 않는다.
    if lock.removeStaleLockFile() and lock.tryLock(0):
        return lock
    raise RuntimeError(str(data_dir() / "app.lock"))


def already_running():
    """먼저 켜 둔 앱이 있으면 그 창을 앞으로 부른다."""
    socket = QLocalSocket()
    socket.connectToServer(server_name())
    if not socket.waitForConnected(300):
        return False
    socket.write(b"show")
    socket.waitForBytesWritten(300)
    socket.disconnectFromServer()
    return True


def log_error(kind, error, trace):
    """화면이 없는 실행 파일에서도 원인을 알 수 있게 오류만 파일에 남긴다. 누른 키는 적지 않는다."""
    text = "".join(traceback.format_exception(kind, error, trace))
    if sys.stderr:
        sys.stderr.write(text)
    try:
        path = data_dir() / "error.log"
        old = path.read_text("utf-8")[-20000:] if path.exists() else ""
        path.write_text(f"{old}{datetime.now():%Y-%m-%d %H:%M:%S}\n{text}\n", "utf-8")
    except OSError:
        pass


def run(argv):
    sys.excepthook = log_error
    qt = QApplication(argv)
    qt.setApplicationName(APP_NAME)
    qt.setQuitOnLastWindowClosed(False)
    qt.setStyle("Fusion")
    qt.setWindowIcon(theme.app_icon())
    try:
        lock = lock_or_show()
        if lock is None:
            return 0
        app = App(qt, Store())
    except Exception as e:
        log_error(type(e), e, e.__traceback__)
        i18n.set_language("")
        QMessageBox.critical(None, tr("app"), tr("start_failed", e, data_dir()))
        return 1
    server = QLocalServer()
    server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
    QLocalServer.removeServer(server_name())
    server.listen(server_name())
    server.newConnection.connect(lambda: (server.nextPendingConnection().deleteLater(), app.show_window()))
    app.start(hidden="--tray" in argv)
    try:
        return qt.exec()
    finally:
        app.stop()
        lock.unlock()
