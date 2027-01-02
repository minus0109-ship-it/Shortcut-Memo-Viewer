import json
import sys

import pytest
from PyQt6.QtCore import QEvent, Qt
from PyQt6.QtGui import QColor, QKeyEvent
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication, QFileDialog, QMessageBox

from smv import app as app_module
from smv import i18n, keys, theme, winapi
from smv.dialogs import NoteDialog, ProfileDialog, SettingsDialog
from smv.widgets import COMBO


def press(c, *names):
    for name in names:
        c.on_press(name, 1)


def release(c, *names):
    for name in names:
        c.on_release(name)


def listed(widget):
    return [widget.item(i).data(COMBO) for i in range(widget.count())]


def test_capture_then_type_then_enter(c, qapp):
    dialog = NoteDialog(c)
    dialog.show()
    assert c.capture is dialog.field
    press(c, "ctrl_l", "shift_l", "f9")
    release(c, "f9", "shift_l", "ctrl_l")
    assert dialog.field.combo == "ctrl+shift+f9" and c.capture is None
    assert dialog.mods["ctrl"].isChecked() and dialog.key_box.currentData() == "f9"
    QTest.keyClicks(dialog.desc, "memo")
    QTest.keyClick(dialog.desc, Qt.Key.Key_Return)
    assert not dialog.isVisible() and c.shortcuts["ctrl+shift+f9"] == {"desc": "memo"}


def test_capture_can_change_modifiers_before_the_key(c, qapp):
    dialog = NoteDialog(c)
    dialog.show()
    press(c, "ctrl_l", "shift_l")
    release(c, "shift_l")
    press(c, "p")
    release(c, "p")
    assert dialog.field.combo == "ctrl+p"
    assert dialog.desc.text() == "파일 빠르게 열기"     # 이미 있는 메모를 바로 고칠 수 있다.
    dialog.desc.setText("다른 설명")
    assert dialog.notice.text()
    dialog.reject()


def test_capture_keeps_dialog_keys_from_acting(c, qapp):
    dialog = NoteDialog(c)
    dialog.show()
    for key in (Qt.Key.Key_Escape, Qt.Key.Key_Return, Qt.Key.Key_Tab):
        QApplication.sendEvent(dialog.field, QKeyEvent(QEvent.Type.KeyPress, key, Qt.KeyboardModifier.NoModifier))
        assert dialog.isVisible() and c.capture is dialog.field
    dialog.reject()
    assert c.capture is None


def test_keys_already_held_are_ignored(c, qapp, monkeypatch):
    monkeypatch.setattr(winapi, "IS_WINDOWS", True)
    monkeypatch.setattr(winapi, "is_key_down", lambda vk: vk in (0x11, 0x4E))
    dialog = NoteDialog(c)
    dialog.show()
    press(c, "n")
    release(c, "n", "ctrl_l")
    assert c.capture is dialog.field and not dialog.field.combo
    press(c, "n")
    release(c, "n")
    assert dialog.field.combo == "n"
    dialog.reject()


def test_save_and_add_another(c, qapp):
    dialog = NoteDialog(c)
    dialog.show()
    press(c, "f9")
    release(c, "f9")
    dialog.desc.setText("하나")
    dialog.save_next()
    assert dialog.isVisible() and dialog.field.combo == "" and c.capture is dialog.field
    press(c, "f10")
    release(c, "f10")
    dialog.desc.setText("둘")
    dialog.save()
    assert c.shortcuts["f9"]["desc"] == "하나" and c.shortcuts["f10"]["desc"] == "둘"


def test_pick_mouse_button_without_pressing(c, qapp):
    dialog = NoteDialog(c, "x")
    dialog.mods["ctrl"].click()
    dialog.key_box.setCurrentIndex(dialog.key_box.findData("mouse4"))
    dialog.on_picked()
    dialog.desc.setText("조준")
    dialog.save()
    assert c.shortcuts["ctrl+mouse4"]["desc"] == "조준"


def test_dialog_saves_to_its_own_profile(c, qapp):
    dialog = NoteDialog(c, "f9")
    c.open_profile("Excel")
    dialog.desc.setText("x")
    dialog.save()
    assert "f9" not in c.shortcuts and "f9" in c.store.load("VS Code")["shortcuts"]


def test_clicking_keyboard_keys(app, c, monkeypatch):
    opened = []
    monkeypatch.setattr(app.window, "edit_note", opened.append)
    view = app.window.keyboard
    view.resize(1000, 400)
    for key_id in ("ctrl", "shift", "p"):
        key = next(k for k in view.keys if k.id == key_id)
        QTest.mouseClick(view, Qt.MouseButton.LeftButton, pos=key.rect.center().toPoint())
    assert opened == ["ctrl+shift+p"]


def pressed_sides(view):
    return [k.side for k in view.keys if view.is_pressed(k)]


@pytest.mark.parametrize("name, side", [("ctrl_l", "ctrl_l"), ("shift_r", "shift_r"), ("win_l", "win_l"),
                                        ("hangul", "alt_r"), ("hanja", "ctrl_r")])
def test_only_the_pressed_side_lights(app, c, name, side):
    c.own_window_active = lambda: True
    press(c, name)
    assert pressed_sides(app.window.keyboard) == [side]


def test_search_and_filter(app, c):
    w = app.window
    w.search.setText("파일")
    assert set(listed(w.list)) == {"ctrl+p", "ctrl+f", "ctrl+h", "ctrl+shift+f"}
    press(c, "ctrl_l", "shift_l")
    assert listed(w.list) == ["ctrl+shift+f"]
    c.clear_keys()
    w.search.setText("없는 말")
    assert w.stack.currentWidget() is w.empty
    w.escape()
    assert w.search.text() == "" and listed(w.list)[0] == "ctrl+shift+p"


def test_delete_and_undo_from_list(app, c):
    w = app.window
    w.list.setCurrentRow(1)
    combo = w.list.currentItem().data(COMBO)
    w.delete_selected()
    assert combo not in c.shortcuts and not w.undo_button.isHidden()
    w.undo_button.click()
    assert combo in c.shortcuts and w.undo_button.isHidden()


def test_status_line(app, c):
    w = app.window
    c.app = "foo.exe"
    c.follow_app()
    assert "foo.exe" in w.status.text() and not w.link_button.isHidden()
    c.app_elevated = True
    c.status_changed.emit()
    assert "관리자 권한" in w.status.text() and w.link_button.isHidden()
    c.set_paused(True)
    assert w.status.text() == i18n.tr("status_paused") and w.pause_button.text() == "다시 시작"


@pytest.mark.parametrize("reply, desc", [(QMessageBox.StandardButton.No, "셀 내용 고치기"),
                                         (QMessageBox.StandardButton.Yes, "other")])
def test_import_same_name_asks(app, c, answers, tmp_path, reply, desc):
    path = tmp_path / "excel.json"
    path.write_text('{"shortcuts": {"f2": {"desc": "other"}}}')
    answers.reply = reply
    app.window.import_profile(str(path))
    assert len(answers.asked) == 1 and c.store.load("Excel")["shortcuts"]["f2"]["desc"] == desc


def test_bad_import_and_export(app, c, answers, tmp_path, monkeypatch):
    path = tmp_path / "bad.json"
    path.write_text("[]")
    app.window.import_profile(str(path))
    assert len(answers.warned) == 1 and "bad" not in c.store.names()
    out = tmp_path / "out.json"
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *a, **k: (str(out), ""))
    app.window.export_profile()
    assert json.loads(out.read_text("utf-8"))["shortcuts"] == c.shortcuts


def test_profile_dialog_for_current_app(app, c):
    c.app = "photoshop.exe"
    dialog = ProfileDialog(c, None, c.app)
    assert dialog.name.text() == "Photoshop" and dialog.app_list() == ["photoshop.exe"]
    dialog.add_current()
    assert dialog.app_list() == ["photoshop.exe"]
    dialog.save()
    assert c.profile == "Photoshop" and app.window.profiles.currentData() == "Photoshop"
    dialog = ProfileDialog(c, None, c.app)
    dialog.save()
    assert dialog.notice.text()


def test_overlay_toggle_hold_and_focus(app, c):
    o = app.overlay
    flags = o.windowFlags()
    assert flags & Qt.WindowType.WindowDoesNotAcceptFocus and flags & Qt.WindowType.WindowStaysOnTopHint
    c.overlay_requested.emit()
    assert o.isVisible()
    c.hold_changed.emit(False)
    assert o.isVisible()
    c.overlay_requested.emit()
    assert not o.isVisible()
    c.hold_changed.emit(True)
    assert o.isVisible()
    c.hold_changed.emit(False)
    assert not o.isVisible()


def test_overlay_view_click_through_and_place(app, c):
    o = app.overlay
    o.toggle()
    c.set_setting("overlay_view", "list")
    press(c, "ctrl_l", "shift_l")
    assert set(listed(o.list)) == {"ctrl+shift+p", "ctrl+shift+f", "ctrl+shift+k"}
    c.set_setting("overlay_click_through", True)
    assert o.isVisible() and o.windowFlags() & Qt.WindowType.WindowTransparentForInput
    c.settings["overlay_pos"] = [99999, 99999]
    o.place(900)
    assert o.screen().availableGeometry().contains(o.geometry())


def test_settings_apply_at_once(app, c, qapp):
    dialog = SettingsDialog(c, app.window)
    c.set_setting("text_size", 225)
    assert f"font-size: {theme.font_px(c.settings)}px" in app.window.styleSheet()
    c.set_setting("layout", "104key")
    assert len(app.window.keyboard.keys) == len(app.overlay.keyboard.keys) == 104
    assert c.store.__class__().settings["text_size"] == 225
    dialog.close()


def test_hotkey_without_modifier_is_refused(app, c, qapp):
    dialog = SettingsDialog(c, app.window)
    dialog.show()
    field = dialog.warnings["hotkey_overlay"].parent().findChildren(type(NoteDialog(c, "x").field))[0]
    field.begin()
    press(c, "f3")
    release(c, "f3")
    assert c.settings["hotkey_overlay"] == "ctrl+shift+f1" and dialog.warnings["hotkey_overlay"].text()
    field.begin()
    press(c, "ctrl_l", "f3")
    release(c, "f3")
    assert c.settings["hotkey_overlay"] == "ctrl+f3" and not dialog.warnings["hotkey_overlay"].text()
    dialog.close()


def test_language_change_rebuilds_windows(app, c, qapp):
    app.window.show()
    old = app.window
    c.set_setting("lang", "en")
    for _ in range(3):
        qapp.processEvents()
    assert app.window is not old and app.window.isVisible()
    assert app.window.windowTitle() == "Shortcut Memo Viewer"
    press(c, "ctrl_l")
    c.set_note("f9", "x")
    assert "Saved F9" == app.window.toast.text()


def test_every_text_has_matching_placeholders():
    for key, (ko, en) in i18n.TEXT.items():
        assert {p for p in "01" if f"{{{p}}}" in ko} == {p for p in "01" if f"{{{p}}}" in en}, key


@pytest.mark.parametrize("mode", ["light", "dark"])
def test_contrast(c, mode):
    c.settings["theme"] = mode
    colors = theme.colors(c.settings)
    for text in ("text", "muted"):
        for back in ("window", "panel"):
            assert theme.contrast(colors[text], colors[back]) >= 4.5
    assert theme.contrast(colors["accent"], colors["accent_text"]) >= 4.5
    assert theme.contrast(colors["control"], colors["window"]) >= 3
    for key in theme.COLOR_KEYS:
        assert theme.contrast(colors[key], theme.text_on(colors[key])) >= 4.5
    assert QColor(colors["base_color"]).isValid()


def test_close_hides_to_tray_or_quits(app, c, qapp, monkeypatch):
    w = app.window
    w.show()
    w.on_hide_to_tray = lambda: True
    w.close()
    assert not w.isVisible() and not w.quitting
    quits = []
    monkeypatch.setattr(QApplication, "quit", lambda *a: quits.append(1))
    w.on_hide_to_tray = lambda: False
    w.show()
    w.close()
    assert quits


def test_second_start_shows_the_first_window(qapp, monkeypatch):
    monkeypatch.setattr(app_module, "server_name", lambda: "smv-test-server")
    assert not app_module.already_running()
    server = app_module.QLocalServer()
    app_module.QLocalServer.removeServer("smv-test-server")
    assert server.listen("smv-test-server")
    assert app_module.already_running()
    server.close()


@pytest.mark.skipif(sys.platform != "win32", reason="Windows")
def test_windows_calls():
    import os
    name, elevated = winapi.process_info(os.getpid())
    assert name.lower().startswith("python") and not elevated
    assert winapi.process_info(0) == ("", False)
    assert winapi.start_command().endswith("--tray") and len(winapi.start_command()) > 10
    assert keys.VK["p"] == 0x50




def test_changing_keys_drops_text_from_another_note(c, qapp):
    dialog = NoteDialog(c)
    dialog.field.set_combo("ctrl+shift+p")
    dialog.load_existing()
    assert dialog.pin.isChecked()
    dialog.field.set_combo("ctrl+f9")
    dialog.load_existing()
    assert dialog.desc.text() == "" and not dialog.pin.isChecked()
    dialog.desc.setText("mine")
    dialog.field.set_combo("ctrl+p")
    dialog.load_existing()
    assert dialog.desc.text() == "mine"


def test_delete_after_profile_switch(c, qapp):
    dialog = NoteDialog(c, "ctrl+p", True)
    c.open_profile("Excel")
    dialog.delete()
    assert "ctrl+p" not in c.store.load("VS Code")["shortcuts"]


@pytest.mark.parametrize("keep, combo", [(True, "win+v"), (False, "")])
def test_shortcut_that_opens_another_window(c, qapp, keep, combo):
    from PyQt6.QtGui import QFocusEvent
    from smv.dialogs import CaptureField
    field = CaptureField(c, keep=keep)
    field.begin()
    press(c, "win_l", "v")
    QApplication.sendEvent(field, QFocusEvent(QEvent.Type.FocusOut, Qt.FocusReason.ActiveWindowFocusReason))
    assert field.combo == combo and c.capture is None


def test_add_note_can_make_a_profile_for_the_app(app, c, monkeypatch):
    c.app = "game.exe"
    c.follow_app()
    dialog = NoteDialog(c, "e")
    assert not dialog.make_button.isHidden()
    monkeypatch.setattr(ProfileDialog, "exec", lambda self: (self.save(), 1)[1])
    dialog.make_button.click()
    dialog.desc.setText("줍기")
    dialog.save()
    assert c.store.load("Game")["shortcuts"]["e"]["desc"] == "줍기" and c.app_linked


def test_wheel_does_not_change_settings(app, c, qapp):
    from PyQt6.QtCore import QPoint, QPointF
    from PyQt6.QtGui import QWheelEvent
    from PyQt6.QtWidgets import QComboBox, QSlider
    dialog = SettingsDialog(c, app.window)
    dialog.show()
    before = dict(c.settings)
    for widget in dialog.findChildren(QComboBox) + dialog.findChildren(QSlider):
        QApplication.sendEvent(widget, QWheelEvent(
            QPointF(5, 5), QPointF(5, 5), QPoint(), QPoint(0, -120), Qt.MouseButton.NoButton,
            Qt.KeyboardModifier.NoModifier, Qt.ScrollPhase.NoScrollPhase, False))
    assert c.settings == before
    dialog.close()


def test_first_key_does_not_change_the_profile(app, c, qapp):
    app.window.show()
    app.window.activateWindow()
    qapp.processEvents()
    assert app.window.focusWidget() is app.window.keyboard


def test_selection_survives_a_modifier(app, c):
    w = app.window
    w.list.setCurrentRow(listed(w.list).index("f12"))
    press(c, "ctrl_l")
    release(c, "ctrl_l")
    assert w.list.currentItem().data(COMBO) == "f12"


def test_notes_with_tags_are_plain_text(app, c):
    from smv.widgets import tooltip
    assert app.window.note.textFormat() == app.overlay.note.textFormat() == Qt.TextFormat.PlainText
    assert "&lt;b&gt;" in tooltip("<b>") and tooltip("") == ""


def test_failed_hotkey_is_shown(app, c, monkeypatch):
    monkeypatch.setattr(winapi, "IS_WINDOWS", True)
    monkeypatch.setattr(winapi, "register_hotkey", lambda *a: False)
    c.register_hotkeys()
    c.status_changed.emit()
    assert "Ctrl+Shift+F1" in app.window.status.text() and "Ctrl" not in app.window.guide_button.toolTip()


def test_overlay_comes_back_on_screen_and_closes(app, c):
    o = app.overlay
    o.move(99999, 99999)
    c.hold_changed.emit(True)
    assert o.screen().availableGeometry().contains(o.geometry())
    o.close_button.click()
    assert not o.isVisible() and not o.sticky


def test_list_guide_can_be_resized(app, c):
    from PyQt6.QtCore import QPoint
    o = app.overlay
    c.set_setting("overlay_view", "list")
    o.toggle()
    size, corner = o.size(), QPoint(o.width() - 4, o.height() - 4)
    QTest.mousePress(o, Qt.MouseButton.LeftButton, pos=corner)
    QTest.mouseMove(o, corner + QPoint(40, -50))
    QTest.mouseRelease(o, Qt.MouseButton.LeftButton)
    o.save_place()
    assert (o.width(), o.height()) == (size.width() + 40, size.height() - 50)
    o.place(900)
    assert c.settings["overlay_list_size"] == [o.width(), o.height()]


def test_app_names_get_an_extension(app, c):
    dialog = ProfileDialog(c, None, "")
    dialog.apps.setText("Excel, my.app, code.EXE")
    assert dialog.app_list() == ["Excel.exe", "my.app.exe", "code.EXE"]


def test_second_copy_is_refused(folder):
    first = app_module.lock_or_show()
    assert first and first.isLocked()
    first.unlock()


@pytest.mark.parametrize("content", [b"", bytes(40)])
def test_damaged_lock_file_does_not_block_start(folder, content):
    folder.mkdir(parents=True)
    (folder / "app.lock").write_bytes(content)
    lock = app_module.lock_or_show()
    assert lock.isLocked()
    lock.unlock()


def test_undo_click_keeps_focus_and_long_message_keeps_size(app, c, qapp):
    w = app.window
    w.show()
    w.activateWindow()
    qapp.processEvents()
    c.set_note("f9", "x")
    QTest.mouseClick(w.undo_button, Qt.MouseButton.LeftButton)
    assert w.focusWidget() is w.keyboard
    c.set_note("f9", "x")
    w.undo_button.setFocus()
    w.hide_toast()
    assert w.focusWidget() is w.keyboard
    width = w.width()
    w.show_message("imported_unlinked|" + "이름" * 20 + "|" + ", ".join(["longprogramname.exe"] * 8), True)
    qapp.processEvents()
    assert w.width() == width


def test_typing_first_keeps_the_pin(c, qapp):
    dialog = NoteDialog(c)
    dialog.desc.setText("mine")
    dialog.field.set_combo("ctrl+shift+p")
    dialog.load_existing()
    assert dialog.pin.isChecked() and dialog.desc.text() == "mine"
    dialog.field.set_combo("ctrl+f9")
    dialog.load_existing()
    assert not dialog.pin.isChecked()
