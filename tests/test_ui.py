import json
import sys

import pytest
from PyQt6.QtCore import QEvent, Qt
from PyQt6.QtGui import QColor, QKeyEvent
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication, QFileDialog, QLabel, QMenu, QMessageBox

from smv import app as app_module
from smv import i18n, keys, theme, winapi
from smv.dialogs import CaptureField, NoteDialog, ProfileDialog, SettingsDialog
from smv.keyboard_view import KeyboardView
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
    assert "관리자 권한" in w.note.text() and w.link_button.isHidden()
    c.set_paused(True)
    assert w.note.text() == i18n.tr("status_paused") and w.pause_button.text() == "키 읽기 계속"
    assert w.status.text() == i18n.tr("off_hint") and w.edit_button.isHidden()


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


def test_ctrl_z_only_undoes_what_was_just_changed(app, c):
    w = app.window
    c.set_note("f9", "x")
    w.hide_toast()
    w.undo_recent()
    assert "f9" in c.shortcuts
    c.set_note("f10", "y")
    w.undo_recent()
    assert "f10" not in c.shortcuts and "f9" in c.shortcuts
    assert w.toast.text() == "VS Code: F10 되돌림" and not w.undo_button.isHidden()


def test_linking_an_app_to_an_existing_profile(app, c, monkeypatch):
    c.app = "calc.exe"
    c.follow_app()
    w = app.window
    w.fill_link_menu()
    actions = {a.text(): a for a in w.link_menu.actions()}
    actions["'Excel' 프로필에 연결"].trigger()
    assert "calc.exe" in c.store.load("Excel")["metadata"]["apps"] and c.app_linked and c.profile == "Excel"
    assert "EXCEL.EXE" in [a.upper() for a in c.store.load("Excel")["metadata"]["apps"]]
    assert w.link_button.isHidden() and "calc.exe" in w.toast.text()


def test_new_profile_with_a_used_name_offers_to_link(app, c):
    dialog = ProfileDialog(c, None, "excel2.exe")
    dialog.name.setText("")
    dialog.save()
    assert dialog.notice.text() == i18n.tr("name_needed")
    dialog.name.setText("excel")
    dialog.save()
    assert not dialog.link.isHidden() and "Excel" in dialog.link.text()
    dialog.link.click()
    assert dialog.result() and "excel2.exe" in c.store.load("Excel")["metadata"]["apps"]


def test_disabled_save_looks_disabled(app, c, qapp):
    dialog = NoteDialog(c, parent=app.window)
    dialog.show()
    dialog.field.end()
    qapp.processEvents()

    def fill():
        return dialog.save_button.grab().toImage().pixelColor(8, dialog.save_button.height() // 2).name()
    accent = theme.colors(c.settings)["accent"]
    assert not dialog.save_button.isEnabled() and fill() != accent and dialog.needed.isHidden()
    dialog.field.set_combo("f9")
    dialog.refresh()
    assert not dialog.needed.isHidden()
    dialog.desc.setText("x")
    qapp.processEvents()
    assert fill() == accent and dialog.needed.isHidden()
    dialog.reject()


def test_hangul_note_is_drawn_on_right_alt(app, c):
    view = app.window.keyboard
    assert [(k.side, k.also) for k in view.keys if k.also] == [("alt_r", "hangul"), ("ctrl_r", "hanja")]
    before = view.grab().toImage()
    c.set_note("hangul", "전환")
    assert view.grab().toImage() != before
    key = next(k for k in view.keys if k.also == "hangul")
    other = next(k for k in view.keys if k.side == "alt_l")
    image = view.grab().toImage()
    saved = QColor(theme.colors(c.settings)["saved_color"])

    def has(k):
        r = k.rect.toRect().adjusted(4, 4, -4, -4)
        return any(image.pixelColor(x, r.bottom()) == saved for x in range(r.left(), r.right()))
    assert has(key) and not has(other)


def test_shell_windows_are_not_apps(monkeypatch):
    if not winapi.IS_WINDOWS:
        pytest.skip("Windows")
    monkeypatch.setattr(winapi, "process_info", lambda pid: ("SearchHost.exe", False))
    monkeypatch.setattr(winapi.os, "getpid", lambda: -1)
    assert winapi.foreground_app() is None


def test_quit_from_the_menu(app, c, monkeypatch):
    done = []
    monkeypatch.setattr(app.window, "on_quit", lambda: done.append(1))
    next(a for a in app.window.menu_button.menu().actions() if a.text() == "종료").trigger()
    assert done


def test_memo_shrinks_to_fit_large_text(app, c):
    from PyQt6.QtCore import QRectF
    from PyQt6.QtGui import QFont, QFontMetricsF
    view = app.window.keyboard
    font = QFont(view.font())
    font.setPixelSize(12)
    metrics = QFontMetricsF(font)
    lines, whole = view.wrap(QRectF(0, 0, 400, 40), "파일 빠르게 열기", metrics)
    assert whole and lines == ["파일 빠르게 열기"]
    lines, whole = view.wrap(QRectF(0, 0, 30, metrics.height()), "파일 빠르게 열기", metrics)
    assert not whole and len(lines) == 1


def test_clicking_a_dotted_key_offers_its_notes(app, c, monkeypatch):
    opened = []
    monkeypatch.setattr(app.window, "edit_note", opened.append)
    menu = app.window.key_menu("s", ["ctrl+s"])
    texts = [a.text() for a in menu.actions() if a.text()]
    assert texts == ["Ctrl+S   저장", "S에 새로 추가…"]
    for action in menu.actions():
        action.trigger()
    assert opened == ["ctrl+s", "s"]


@pytest.mark.parametrize("state", ["normal", "off", "paused", "unlinked"])
@pytest.mark.parametrize("lang", ["ko", "en"])
@pytest.mark.parametrize("size", [100, 150, 200])
def test_rows_keep_their_size_after_saving(app, c, qapp, state, lang, size):
    c.set_setting("lang", lang)
    c.set_setting("text_size", size)
    qapp.processEvents()
    w = app.window
    if state == "off":
        c.save_profile("VS Code", "VS Code", [], False)
    elif state == "paused":
        c.set_paused(True)
    elif state == "unlinked":
        c.app = "Photoshop.exe"
        c.follow_app()
    w.resize(1180, 680)
    w.show()

    def height():
        for _ in range(3):
            qapp.processEvents()
        return w.keyboard.height()
    before = height()
    c.set_note("f9", "x")
    assert not w.toast.isHidden() and height() == before
    w.hide_toast()
    assert height() == before and not w.status.isHidden()
    assert w.link_button.isHidden() == (state != "unlinked")
    assert not w.list.horizontalScrollBar().isVisible()


def test_empty_states(app, c):
    w = app.window
    c.toggle_virtual("win")
    assert w.empty.text() == "Win 단축키 메모가 없습니다." and w.stack.currentWidget() is w.empty
    c.toggle_virtual("win")
    w.search.setText("zzz")
    assert w.empty.text() == i18n.tr("not_found")
    w.search.clear()
    c.open_profile(None)
    assert w.empty.text() == i18n.tr("empty_no_profile") and w.note.text() == i18n.tr("no_profile")


def test_profile_with_key_reading_off_says_so(app, c):
    c.save_profile("VS Code", "VS Code", [], False)
    w = app.window
    assert w.note.text() == i18n.tr("status_profile_off", "VS Code")
    assert w.status.text() == i18n.tr("off_hint_profile")


def test_message_box_buttons_follow_the_language(app, c, qapp):
    def yes():
        box = QMessageBox(QMessageBox.Icon.Question, "t", "t", QMessageBox.StandardButton.Yes)
        return box.button(QMessageBox.StandardButton.Yes).text()
    assert "예" in yes()
    c.set_setting("lang", "en")
    qapp.processEvents()
    assert "Yes" in yes()


def test_same_hotkey_twice_is_refused(app, c):
    dialog = SettingsDialog(c, app.window)
    other = c.settings["hotkey_overlay"]
    before = c.settings["hotkey_add"]
    fields = {f.label: f for f in dialog.findChildren(CaptureField)}
    field = fields[i18n.tr("hotkey_add")]
    field.captured.emit(other)
    assert c.settings["hotkey_add"] == before and field.combo == before
    assert dialog.warnings["hotkey_add"].text() == i18n.tr("hotkey_same", i18n.tr("hotkey_overlay"))
    field.captured.emit("")
    assert field.text() == i18n.tr("hotkey_off")
    dialog.reject()


def test_settings_grow_with_the_text(app, c, qapp):
    dialog = SettingsDialog(c, app.window)
    dialog.show()
    qapp.processEvents()
    c.set_setting("text_size", 225)
    for _ in range(5):
        qapp.processEvents()
    from PyQt6.QtWidgets import QScrollArea
    bar = dialog.findChild(QScrollArea).horizontalScrollBar()
    fits = dialog.page.sizeHint().width() + 40 <= dialog.screen().availableGeometry().width() - 80
    assert bar.maximum() == 0 or not fits
    dialog.reject()


def test_tab_and_space_keep_the_shortcut_being_edited(c):
    c.own_window_active = lambda: True
    press(c, "ctrl_l", "b")
    release(c, "b", "ctrl_l")
    for key in ("tab", "space", "enter"):
        press(c, key)
        release(c, key)
    assert c.last_combo == "ctrl+b"
    press(c, "ctrl_l", "space")
    assert c.last_combo == "ctrl+space"


def test_arrow_in_closed_profile_box_keeps_focus(app, c, qapp):
    w = app.window
    w.show()
    w.activateWindow()
    w.profiles.setFocus()
    before = c.profile
    QTest.keyClick(w.profiles, Qt.Key.Key_Up)
    assert c.profile != before and w.focusWidget() is w.profiles
    w.profiles.popup_used = True
    w.choose_profile()
    assert w.focusWidget() is w.keyboard


def test_names_for_screen_readers_differ(app):
    assert app.window.menu_button.accessibleName() != app.window.profiles.accessibleName()


@pytest.mark.parametrize("value, frozen, override, written", [
    ("old", True, None, True), ("same", True, None, False), (None, True, None, False),
    ("old", False, None, False), ("old", True, "x", False)])
def test_autostart_moves_to_the_new_version(monkeypatch, value, frozen, override, written):
    if not winapi.IS_WINDOWS:
        pytest.skip("Windows")
    import contextlib
    calls = []

    def query(key, name):
        if value is None:
            raise FileNotFoundError
        return value, 1
    monkeypatch.setattr(winapi.winreg, "OpenKey", lambda *a: contextlib.nullcontext())
    monkeypatch.setattr(winapi.winreg, "QueryValueEx", query)
    monkeypatch.setattr(winapi, "start_command", lambda: "same")
    monkeypatch.setattr(winapi, "set_autostart", lambda *a: calls.append(a))
    monkeypatch.setattr(winapi.sys, "frozen", frozen, raising=False)
    monkeypatch.delenv("SMV_DATA_DIR", raising=False)
    if override:
        monkeypatch.setenv("SMV_DATA_DIR", override)
    winapi.refresh_autostart("x")
    assert bool(calls) == written


def test_linking_tells_when_key_reading_differs(app, c, qapp):
    dialog = ProfileDialog(c, None, "game.exe")
    dialog.show()
    dialog.name.setText("Excel")
    dialog.detect.setChecked(False)
    dialog.save()
    assert i18n.tr("link_keeps_on") in dialog.notice.text() and not dialog.link.isHidden()
    qapp.processEvents()
    for label in dialog.findChildren(QLabel):
        if label.isVisible() and label.wordWrap():
            assert label.height() >= label.heightForWidth(label.width()), label.text()
    dialog.detect.setChecked(True)
    assert i18n.tr("link_keeps_on") not in dialog.notice.text()
    dialog.apps.clear()
    assert dialog.link.isHidden()
    dialog.link_existing()
    assert not dialog.result()
    dialog.reject()


def test_link_message_keeps_the_moved_notice(app, c):
    c.messages.clear()
    c.link_apps("VS Code", ["excel.exe"])
    assert [m[0].split("|")[0] for m in c.messages] == ["links_moved"]


def test_settings_keep_the_size_the_user_chose(app, c, qapp):
    dialog = SettingsDialog(c, app.window)
    dialog.show()
    for _ in range(3):
        qapp.processEvents()
    dialog.resize(dialog.width(), 300)
    c.set_setting("auto_switch", not c.settings["auto_switch"])
    for _ in range(3):
        qapp.processEvents()
    assert dialog.height() == 300
    dialog.fitted = dialog.fitted.expandedTo(dialog.fitted * 2)     # 내용이 줄어든 경우
    c.set_setting("auto_switch", not c.settings["auto_switch"])
    for _ in range(3):
        qapp.processEvents()
    assert dialog.height() == 300
    dialog.reject()


def test_tray_start_names_only_the_hotkey_problem(app, c):
    if not winapi.IS_WINDOWS:
        pytest.skip("Windows")
    c.save_profile("VS Code", "VS Code", [], False)
    assert app.window.hotkey_problem() == ""
    c.failed_hotkeys = {"hotkey_overlay"}
    app.window.refresh_status()
    assert app.window.hotkey_problem() in app.window.status.text()
    assert "관리" not in app.window.hotkey_problem()


def test_hangul_note_stays_while_shift_is_held(app, c, monkeypatch):
    c.set_note("hangul", "전환")
    c.set_note("alt+shift+f", "정리")
    c.toggle_virtual("shift")
    drawn = []
    original = KeyboardView.wrap
    monkeypatch.setattr(KeyboardView, "wrap", staticmethod(lambda a, memo, m: drawn.append(memo) or original(a, memo, m)))
    app.window.keyboard.grab()
    assert "전환" in drawn


def test_clicking_the_key_that_shows_a_hangul_note(app, c, monkeypatch):
    w, opened = app.window, []
    w.on_key_clicked("alt", "hangul")
    assert c.virtual == {"alt"}
    w.on_key_clicked("alt", "hangul")
    c.set_note("hangul", "전환")
    monkeypatch.setattr(w, "edit_note", opened.append)
    monkeypatch.setattr(QMenu, "exec", lambda menu, *a: [x.trigger() for x in menu.actions()])
    w.on_key_clicked("alt", "hangul")
    assert opened == ["hangul"] and c.virtual == {"alt"}


def test_ctrl_z_in_the_search_box(app, c, qapp):
    w = app.window
    w.show()
    w.activateWindow()
    qapp.processEvents()
    w.search.setFocus()
    c.set_note("f9", "x")
    QTest.keyClick(w.search, Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
    assert "f9" not in c.shortcuts
    c.set_note("f9", "x")
    QTest.keyClicks(w.search, "ab")
    QTest.keyClick(w.search, Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
    assert "f9" in c.shortcuts and w.search.text() != "ab"


def test_undo_message_with_a_pipe_key(app, c):
    c.set_note("shift+|", "x")
    c.undo()
    assert app.window.toast.text() == "VS Code: Shift+| 되돌림"


def test_long_notes_are_measured_quickly(app):
    """긴 메모도 글자 하나씩 줄여 가며 재지 않는다."""
    from PyQt6.QtCore import QRectF

    class Metrics:
        calls = 0

        def height(self):
            return 10

        def horizontalAdvance(self, text):
            self.calls += 1
            return len(text) * 5

        def elidedText(self, text, mode, width):
            return text if len(text) * 5 <= width else "…"
    metrics = Metrics()
    lines, whole = KeyboardView.wrap(QRectF(0, 0, 50, 40), "가나 " * 300, metrics)
    assert lines[0] == "가나 가나 가나" and not whole and metrics.calls < 40
