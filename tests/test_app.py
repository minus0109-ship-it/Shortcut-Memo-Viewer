import json
import os
import shutil
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import pytest
from PyQt6.QtCore import QEvent, Qt
from PyQt6.QtGui import QKeyEvent
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication, QDialog, QFileDialog, QInputDialog, QMessageBox

import main
import profile_manager
import settings_manager

YES = QMessageBox.StandardButton.Yes
NO = QMessageBox.StandardButton.No
CANCEL = QMessageBox.StandardButton.Cancel


@pytest.fixture(scope="session")
def qapp():
    yield QApplication.instance() or QApplication([])


@pytest.fixture
def box(monkeypatch):
    """메시지 창 대신 answer로 답하고, 뜬 내용을 기록한다."""
    class Box:
        answer = YES
        asked = []
        warned = []
    Box.asked, Box.warned = [], []
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: Box.asked.append(a[2]) or Box.answer)
    monkeypatch.setattr(QMessageBox, "warning", lambda *a, **k: Box.warned.append(a[2]))
    return Box


@pytest.fixture
def app(qapp, box, tmp_path, monkeypatch):
    profiles = tmp_path / "profiles"
    shutil.copytree(ROOT / "profiles", profiles)
    (profiles / "Game.json").write_text('{"shortcuts": {"a": {"desc": "left"}}}', encoding="utf-8")
    monkeypatch.setattr(profile_manager, "PROFILE_DIR", str(profiles))
    monkeypatch.setattr(settings_manager, "SETTINGS_FILE", str(tmp_path / "settings.json"))
    monkeypatch.setattr(main, "LANG", "ko")
    monkeypatch.setattr(main.KeyListenerThread, "start", lambda self: None)
    monkeypatch.setattr(main, "is_modifier_down", lambda name: True)
    window = main.KeyboardApp()
    window.profile_combo.setCurrentText("VS Code")
    return window


def saved(name):
    return json.loads(Path(profile_manager.profile_path(name)).read_text(encoding="utf-8"))["shortcuts"]


def edit(app, combo="f9", desc="new"):
    app.current_profile_data["shortcuts"][combo] = {"desc": desc}
    app.mark_as_modified()


def style_of(app, label):
    return next(b for b in app.buttons if b.label_id == label).styleSheet()


def is_multi(app, label):
    return app.settings["multi_color"] in style_of(app, label)


@pytest.mark.parametrize("combo, keys", [
    ("f5", ["f5"]), ("ctrl+p", ["ctrl", "p"]), ("ctrl+shift+p", ["ctrl", "shift", "p"]),
    ("+", ["+"]), ("ctrl++", ["ctrl", "+"]), ("", []),
])
def test_split_combo(combo, keys):
    assert main.split_combo(combo) == keys


def test_join_combo_order_and_duplicates():
    assert main.join_combo(["p", "shift", "ctrl", "ctrl"]) == "ctrl+shift+p"
    assert main.join_combo(["/", "ctrl"]) == "ctrl+/"


def test_three_key_shortcut(app):
    edit(app, "ctrl+shift+p", "palette")
    app.highlight_key("ctrl_l")
    assert is_multi(app, "p") and is_multi(app, "s")
    app.highlight_key("shift")
    assert is_multi(app, "p") and not is_multi(app, "s")
    app.highlight_key("p")
    assert app.description_label.text() == "[CTRL + SHIFT + P] palette"
    for key in ("p", "shift", "ctrl_l"):
        app.unhighlight_key(key)
    assert not app.pressed_keys and not is_multi(app, "p")


def test_capture_adds_keys_one_by_one(app, monkeypatch):
    opened = []

    class Dialog(main.ShortcutEditDialog):
        def exec(self):
            opened.append(self.mod_input.text())
            if len(opened) < 4:
                self.desc_input.setText("palette")
                self.request_capture()
                return QDialog.DialogCode.Rejected
            self.accept_and_save()
            return self.result()

    monkeypatch.setattr(main, "ShortcutEditDialog", Dialog)
    app.open_edit_dialog("p")
    app.highlight_key("shift")
    app.highlight_key("ctrl_l")
    app.highlight_key("esc")
    assert opened == ["", "shift", "ctrl+shift", "ctrl+shift"]
    assert app.current_profile_data["shortcuts"]["ctrl+shift+p"] == {"desc": "palette"}
    assert app.is_modified


def test_list_edit_before_capture_is_marked_modified(app, monkeypatch):
    class Dialog(main.ShortcutEditDialog):
        def exec(self):
            self.shortcuts_data["f8"] = {"desc": "x"}
            self.request_capture()
            return QDialog.DialogCode.Rejected

    monkeypatch.setattr(main, "ShortcutEditDialog", Dialog)
    app.open_edit_dialog("f8")
    assert app.is_modified


def make_dialog(mod="ctrl", desc="new"):
    return main.ShortcutEditDialog("p", {"ctrl+p": {"desc": "old"}}, mod, desc)


@pytest.mark.parametrize("answer, expected", [(YES, "new"), (NO, "old")])
@pytest.mark.parametrize("action", ["add_or_update", "accept_and_save"])
def test_overwrite_asks(qapp, box, action, answer, expected):
    box.answer = answer
    dialog = make_dialog()
    getattr(dialog, action)()
    assert len(box.asked) == 1 and "old" in box.asked[0]
    assert dialog.shortcuts_data["ctrl+p"]["desc"] == expected
    if answer == NO:
        assert dialog.desc_input.text() == "new"
        assert dialog.result() != QDialog.DialogCode.Accepted


def test_editing_selected_item_does_not_ask(qapp, box):
    dialog = make_dialog("", "")
    dialog.on_item_clicked(dialog.list_widget.item(0))
    dialog.desc_input.setText("new")
    dialog.add_or_update()
    assert not box.asked and dialog.shortcuts_data["ctrl+p"]["desc"] == "new"


def test_switch_saves_to_the_edited_profile(app, box):
    edit(app)
    app.profile_combo.setCurrentText("Game")
    assert "f9" in saved("VS Code")
    assert saved("Game") == {"a": {"desc": "left"}}
    assert app.loaded_profile == "Game" and not app.is_modified


def test_switch_discard_and_cancel(app, box):
    edit(app)
    box.answer = CANCEL
    app.profile_combo.setCurrentText("Game")
    assert app.profile_combo.currentText() == "VS Code" and app.is_modified
    box.answer = NO
    app.profile_combo.setCurrentText("Game")
    assert app.loaded_profile == "Game" and "f9" not in saved("VS Code")


def test_opening_manager_keeps_unsaved_edits(app, box):
    edit(app)
    main.ProfileManagerDialog(app)
    assert not box.asked and app.is_modified and app.profile_combo.currentText() == "VS Code"
    app.save_profile_data()
    assert "f9" in saved("VS Code")


def test_redrawing_layout_keeps_unsaved_edits(app, box):
    edit(app)
    app.draw_keyboard()
    assert not box.asked and app.is_modified and "f9" in app.current_profile_data["shortcuts"]


def test_failed_save_keeps_edits(app, box, monkeypatch):
    def fail(*a):
        raise PermissionError("locked")
    monkeypatch.setattr(profile_manager, "write_profile", fail)
    edit(app)
    app.profile_combo.setCurrentText("Game")
    assert box.warned and app.is_modified and app.profile_combo.currentText() == "VS Code"


@pytest.mark.parametrize("name", ["a/b", "a:b", "con", "x.", "nul.txt"])
def test_bad_profile_name(app, box, monkeypatch, name):
    before = profile_manager.get_profiles()
    monkeypatch.setattr(QInputDialog, "getText", lambda *a, **k: (name, True))
    main.ProfileManagerDialog(app).new_profile()
    assert len(box.warned) == 1 and profile_manager.get_profiles() == before


def test_new_and_duplicate_profile(app, box, monkeypatch):
    monkeypatch.setattr(QInputDialog, "getText", lambda *a, **k: ("포토샵 v1.0", True))
    dialog = main.ProfileManagerDialog(app)
    dialog.new_profile()
    assert saved("포토샵 v1.0") == {} and not box.warned
    dialog.new_profile()
    assert len(box.warned) == 1


@pytest.mark.parametrize("text", ["[]", "{", '{"shortcuts": {"a": "b"}}', '{"shortcuts": {"a": {"desc": "\\ud83d"}}}', "[" * 200000])
def test_bad_import_is_rejected(app, box, monkeypatch, tmp_path, text):
    path = tmp_path / "bad.json"
    path.write_text(text)
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *a, **k: (str(path), ""))
    main.ProfileManagerDialog(app).load_profile_external()
    assert len(box.warned) == 1 and "bad" not in profile_manager.get_profiles()


@pytest.mark.parametrize("answer, desc", [(NO, "left"), (YES, "other")])
def test_import_same_name_asks(app, box, monkeypatch, tmp_path, answer, desc):
    path = tmp_path / "Game.json"
    path.write_text('{"shortcuts": {"a": {"desc": "other"}}}')
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *a, **k: (str(path), ""))
    app.profile_combo.setCurrentText("Game")
    box.answer = answer
    main.ProfileManagerDialog(app).load_profile_external()
    assert len(box.asked) == 1
    assert saved("Game")["a"]["desc"] == desc == app.current_profile_data["shortcuts"]["a"]["desc"]


def test_import_own_file(app, box, monkeypatch):
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *a, **k: (profile_manager.profile_path("Game"), ""))
    main.ProfileManagerDialog(app).load_profile_external()
    assert not box.asked and saved("Game")


def test_export_includes_unsaved_edits(app, monkeypatch, tmp_path):
    edit(app)
    out = tmp_path / "out.json"
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *a, **k: (str(out), ""))
    dialog = main.ProfileManagerDialog(app)
    dialog.combo.setCurrentText("VS Code")
    dialog.export_profile()
    assert "f9" in json.loads(out.read_text(encoding="utf-8"))["shortcuts"]


def test_broken_profile_is_not_overwritten(app, box):
    path = Path(profile_manager.profile_path("Broken"))
    path.write_text("{ broken")
    app.refresh_profile_combo()
    app.profile_combo.setCurrentText("Broken")
    assert box.warned
    app.open_edit_dialog("a")
    assert not app.save_profile_data() and path.read_text() == "{ broken"


def test_language_change_without_profiles(app):
    for name in profile_manager.get_profiles():
        profile_manager.delete_profile(name)
    app.refresh_profile_combo()
    main.SettingsDialog(dict(app.settings), app).change_lang("English")
    assert app.profile_combo.currentText() == "No Profile"
    assert not app.save_profile_data() and not profile_manager.get_profiles()


@pytest.mark.parametrize("text", [None, "{", "[]", '{"base_color": "#000000"}'])
def test_settings_fall_back_to_defaults(tmp_path, monkeypatch, text):
    path = tmp_path / "settings.json"
    if text is not None:
        path.write_text(text)
    monkeypatch.setattr(settings_manager, "SETTINGS_FILE", str(path))
    settings = settings_manager.load_settings()
    assert settings["press_color"] == "#ff7675"


def test_close_cancel_and_discard(app, box):
    edit(app)
    box.answer = CANCEL
    assert not app.close()
    box.answer = NO
    assert app.close()


def test_held_modifier_does_not_light_the_other_side(app):
    app.highlight_key("ctrl_l")
    right = next(b for b in app.buttons if b.assigned_id == "ctrl_r")
    assert app.settings["multi_color"] not in right.styleSheet() and is_multi(app, "s")


@pytest.mark.parametrize("key, side", [("shift", "shift_l"), ("shift_r", "shift_r"), ("alt_gr", "alt_r"), ("cmd", "win_l")])
def test_only_the_pressed_side_turns_red(app, key, side):
    app.highlight_key(key)
    red = [b.assigned_id for b in app.buttons if app.settings["press_color"] in b.styleSheet()]
    assert red == [side]


def test_missed_release_is_cleared(app, monkeypatch):
    app.highlight_key("cmd")
    app.highlight_key("l")
    monkeypatch.setattr(main, "is_modifier_down", lambda name: name != "win_l")
    app.highlight_key("ctrl_l")
    assert app.pressed_keys == {"ctrl_l"} and is_multi(app, "s")


def test_release_during_capture(app):
    app.highlight_key("ctrl_l")
    app.is_capturing = True
    app.unhighlight_key("ctrl_l")
    assert not app.pressed_keys


@pytest.mark.skipif(sys.platform != "win32", reason="Windows key codes")
@pytest.mark.parametrize("vk, name", [(0x6B, "+"), (0x6F, "/"), (0x61, "1"), (0x50, "p"), (0xBF, "/")])
def test_windows_key_name_with_ctrl(vk, name):
    assert main.key_to_name(main.keyboard.KeyCode(vk=vk, char=None)) == name


def test_profile_switch_cancels_capture(app, monkeypatch):
    monkeypatch.setattr(app, "open_edit_dialog", lambda *a: pytest.fail("dialog opened"))
    app.is_capturing, app.capture_target_key = True, "p"
    app.profile_combo.setCurrentText("Game")
    app.highlight_key("ctrl_l")
    assert not app.is_capturing


def test_closing_dialog_keeps_list_changes(app, monkeypatch):
    class Dialog(main.ShortcutEditDialog):
        def exec(self):
            self.desc_input.setText("x")
            self.add_or_update()
            self.reject()

    monkeypatch.setattr(main, "ShortcutEditDialog", Dialog)
    app.open_edit_dialog("f8")
    assert app.is_modified and app.current_profile_data["shortcuts"]["f8"] == {"desc": "x"}


@pytest.mark.parametrize("combo", ["ctrl+shift+p", "shift+ctrl+p"])
@pytest.mark.parametrize("select", [True, False])
def test_edit_three_keys_in_any_order(qapp, box, combo, select):
    dialog = main.ShortcutEditDialog("p", {combo: {"desc": "old"}}, "ctrl+shift", "")
    if select:
        dialog.mod_input.clear()
        dialog.on_item_clicked(dialog.list_widget.item(0))
        assert dialog.mod_input.text() == "ctrl+shift"
    dialog.desc_input.setText("new")
    dialog.add_or_update()
    assert dialog.shortcuts_data == {combo: {"desc": "new"}}
    assert len(box.asked) == (0 if select else 1)


@pytest.mark.parametrize("answer", [YES, NO])
def test_enter_asks_once(qapp, box, answer):
    box.answer = answer
    dialog = make_dialog()
    dialog.show()
    QTest.keyClick(dialog.desc_input, Qt.Key.Key_Return)
    assert len(box.asked) == 1 and dialog.isVisible() == (answer == NO)
    dialog.close()


def test_held_escape_does_not_close_dialog(qapp, box):
    dialog = make_dialog()
    dialog.show()
    for repeat, visible in [(True, True), (False, False)]:
        event = QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Escape, Qt.KeyboardModifier.NoModifier, "", repeat)
        QApplication.sendEvent(dialog, event)
        assert dialog.isVisible() == visible


def test_profile_file_removed_outside_keeps_edits(app, box):
    edit(app)
    os.remove(profile_manager.profile_path("VS Code"))
    main.ProfileManagerDialog(app)
    assert app.is_modified and app.profile_combo.currentText() == "VS Code"
    assert app.save_profile_data() and "f9" in saved("VS Code")


def test_delete_targets_the_open_profile_and_names_it(app, box):
    edit(app)
    dialog = main.ProfileManagerDialog(app)
    assert dialog.combo.currentData() == "VS Code"
    dialog.del_profile()
    assert "VS Code" in box.asked[0] and len(box.asked) == 1
    assert profile_manager.get_profiles() == ["Game"]
    assert app.loaded_profile == "Game" and not app.is_modified


@pytest.mark.skipif(sys.platform != "win32", reason="case-insensitive file names")
def test_import_name_differs_only_in_case(app, box, monkeypatch, tmp_path):
    path = tmp_path / "game.json"
    path.write_text('{"shortcuts": {}}')
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *a, **k: (str(path), ""))
    app.profile_combo.setCurrentText("Game")
    main.ProfileManagerDialog(app).load_profile_external()
    assert app.loaded_profile == "Game" and app.current_profile_data["shortcuts"] == {}


def test_settings_save_failure_warns(app, box, monkeypatch):
    def fail(*a):
        raise PermissionError("locked")
    monkeypatch.setattr(settings_manager, "save_settings", fail)
    main.SettingsDialog(dict(app.settings), app).change_lang("English")
    assert len(box.warned) == 1


@pytest.mark.parametrize("text", ["[1]", '[["A", {"x": null}, "B"]]', "{"])
def test_bad_layout_warns(app, box, monkeypatch, tmp_path, text):
    (tmp_path / "bad.json").write_text(text)
    monkeypatch.setattr(main, "LAYOUT_DIR", str(tmp_path))
    app.layout_combo.addItem("bad.json")
    app.layout_combo.setCurrentText("bad.json")
    assert len(box.warned) == 1 and not app.buttons
