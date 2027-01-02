import os
import sys
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PyQt6.QtWidgets import QApplication, QMessageBox

from smv import app as app_module
from smv import controller, i18n, winapi
from smv.store import Store


@pytest.fixture(scope="session")
def qapp():
    instance = QApplication.instance() or QApplication([])
    instance.setQuitOnLastWindowClosed(False)
    yield instance


@pytest.fixture
def folder(tmp_path, monkeypatch):
    monkeypatch.setenv("SMV_DATA_DIR", str(tmp_path / "data"))
    return tmp_path / "data"


@pytest.fixture
def c(qapp, folder, monkeypatch):
    """실제 키보드, 전역 단축키, 앞에 있는 앱을 건드리지 않는 컨트롤러"""
    monkeypatch.setattr(controller.KeyReader, "start", lambda self: setattr(self, "listener", True))
    monkeypatch.setattr(controller.KeyReader, "stop", lambda self: setattr(self, "listener", None))
    monkeypatch.setattr(winapi, "register_hotkey", lambda *a: True)
    monkeypatch.setattr(winapi, "unregister_hotkey", lambda *a: None)
    monkeypatch.setattr(winapi, "foreground_app", lambda: None)
    monkeypatch.setattr(winapi, "is_key_down", lambda vk: False)
    i18n.set_language("ko")
    store = Store()
    store.settings["lang"] = "ko"
    result = controller.Controller(store)
    result.errors, result.messages = [], []
    result.error.connect(lambda *a: result.errors.append(a))
    result.message.connect(lambda *a: result.messages.append(a))
    result.open_profile("VS Code")
    yield result
    result._stuck_timer.stop()
    result._app_timer.stop()


@pytest.fixture
def answers(monkeypatch):
    """메시지 창을 띄우지 않고 기록한다."""
    class Box:
        reply = QMessageBox.StandardButton.Yes
        asked = []
        warned = []
    Box.asked, Box.warned = [], []
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: Box.asked.append(a[2]) or Box.reply)
    monkeypatch.setattr(QMessageBox, "warning", lambda *a, **k: Box.warned.append(a[2]))
    return Box


@pytest.fixture
def app(qapp, c, answers, monkeypatch):
    monkeypatch.setattr(app_module, "Controller", lambda store: c)
    monkeypatch.setattr(app_module.QSystemTrayIcon, "isSystemTrayAvailable", staticmethod(lambda: False))
    result = app_module.App(qapp, c.store)
    yield result
    result.window.quitting = True
    for widget in (result.window, result.overlay):
        widget.close()
        widget.deleteLater()
    qapp.processEvents()
