import pytest

from smv import controller as module
from smv import winapi


def test_notes_are_saved_at_once_and_can_be_undone(c):
    c.set_note("ctrl+shift+p", "새 설명")
    assert c.store.load("VS Code")["shortcuts"]["ctrl+shift+p"] == {"desc": "새 설명", "pin": True}
    c.delete_note("ctrl+p")
    assert "ctrl+p" not in c.store.load("VS Code")["shortcuts"]
    c.undo()
    c.undo()
    notes = c.store.load("VS Code")["shortcuts"]
    assert notes["ctrl+p"]["desc"] == "파일 빠르게 열기" and notes["ctrl+shift+p"]["desc"] == "명령 팔레트 열기"
    c.undo()


def test_changing_keys_moves_the_note(c):
    before = c.shortcuts["ctrl+p"]["desc"]
    c.set_note("ctrl+e", before, old_combo="ctrl+p")
    assert "ctrl+p" not in c.shortcuts and c.shortcuts["ctrl+e"]["desc"] == before


def test_note_goes_to_the_named_profile(c):
    c.open_profile("Excel")
    c.set_note("f9", "계산", profile="VS Code")
    assert "f9" not in c.shortcuts and c.store.load("VS Code")["shortcuts"]["f9"]["desc"] == "계산"
    c.undo()
    assert c.profile == "VS Code" and "f9" not in c.shortcuts


def test_undo_keeps_linked_apps(c):
    c.set_note("f9", "x")
    c.save_profile("VS Code", "VS Code", ["Cursor.exe"], True)
    c.undo()
    assert "f9" not in c.shortcuts and c.data["metadata"]["apps"] == ["Cursor.exe"]


def test_failed_save_keeps_the_note_unchanged(c, monkeypatch):
    def fail(*a):
        raise PermissionError("locked")
    monkeypatch.setattr(c.store, "save", fail)
    assert not c.set_note("f9", "x")
    assert "f9" not in c.shortcuts and c.errors and not c._undo


def test_plain_letters_from_other_apps_are_hidden(c):
    for key in "pass":
        c.on_press(key, 1)
    assert not c.pressed and c.last_combo == ""
    c.on_press("shift_l", 1)
    c.on_press("x", 1)
    assert set(c.pressed) == {"shift_l"}


@pytest.mark.parametrize("name", ["hangul", "hanja"])
def test_korean_toggle_keys_are_shown_in_other_apps(c, name):
    c.set_note("f9", "x")
    c.on_press("f9", 1)
    c.on_release("f9")
    c.on_press(name, 1)
    assert set(c.pressed) == {name} and c.last_combo == "f9"
    c.on_press("x", 1)
    assert set(c.pressed) == {name}
    c.on_release(name)
    assert not c.pressed
    c.own_window_active = lambda: True
    c.on_press(name, 1)
    assert c.last_combo == name


def test_letters_with_notes_or_ctrl_are_shown(c):
    c.set_note("e", "상호작용")
    c.on_press("e", 1)
    assert c.last_combo == "e"
    c.clear_keys()
    c.on_press("ctrl_l", 1)
    c.on_press("x", 1)
    assert c.last_combo == "ctrl+x"


def test_show_all_and_own_window(c):
    c.own_window_active = lambda: True
    c.on_press("x", 1)
    assert "x" in c.pressed
    c.clear_keys()
    c.typing_here = lambda: True
    c.on_press("x", 1)
    assert not c.pressed
    c.own_window_active = lambda: False
    c.settings["show_all_keys"] = True
    c.on_press("x", 1)
    assert "x" in c.pressed


def test_missed_release_is_cleared(c, monkeypatch):
    c.on_press("win_l", 0x5B)
    c.on_press("ctrl_l", 0xA2)
    monkeypatch.setattr(winapi, "is_key_down", lambda vk: vk == 0xA2)
    c.drop_stuck_keys()
    assert set(c.pressed) == {"ctrl_l"}


def test_pause_stops_reading(c):
    c.on_press("ctrl_l", 1)
    c.set_paused(True)
    assert c.reader.listener is None and not c.pressed
    c.on_press("ctrl_l", 1)
    assert not c.pressed
    c.set_paused(False)
    assert c.reader.listener


def test_profile_can_turn_reading_off(c):
    c._app_timer.start()
    c.update_reader()
    c.save_profile(None, "게임", ["game.exe"], False)
    assert c.profile == "게임" and c.reader.listener is None
    c.open_profile("VS Code")
    assert c.reader.listener


def follow(c, exe, elevated=False):
    c.app, c.app_elevated = exe, elevated
    c.follow_app()


def test_profile_follows_the_app(c):
    follow(c, "excel.exe")
    assert c.profile == "Excel" and c.app_linked
    follow(c, "unknown.exe")
    assert c.profile == "Windows" and not c.app_linked
    c.settings["fallback_profile"] = ""
    follow(c, "CHROME.EXE")
    follow(c, "unknown.exe")
    assert c.profile == "웹 브라우저"
    assert c.settings["last_profile"] != "웹 브라우저"
    c.settings["auto_switch"] = False
    follow(c, "excel.exe")
    assert c.profile == "웹 브라우저" and c.app_linked


def test_same_app_does_not_undo_a_manual_choice(c, monkeypatch):
    monkeypatch.setattr(winapi, "foreground_app", lambda: ("Code.exe", False))
    c.check_app()
    c.open_profile("Excel")
    c.check_app()
    assert c.profile == "Excel"


def test_hold_shows_guide_only_for_ctrl_alt_win(c):
    seen = []
    c.hold_changed.connect(seen.append)
    c.settings["hold_ms"] = 500
    c.on_press("shift_l", 1)
    assert not c._hold_timer.isActive()
    c.clear_keys()
    c.on_press("ctrl_l", 1)
    assert c._hold_timer.isActive()
    c.on_press("c", 1)
    assert not c._hold_timer.isActive()
    c.clear_keys()
    c.on_press("ctrl_l", 1)
    c._start_hold()
    c.on_release("ctrl_l")
    assert seen == [True, False]


def test_profile_rename_and_links(c):
    c.set_setting("fallback_profile", "VS Code")
    assert c.save_profile("VS Code", "에디터", ["Code.exe", "EXCEL.EXE"], True) is None
    assert c.profile == "에디터" and "VS Code" not in c.store.names()
    assert c.settings["fallback_profile"] == "에디터"
    assert c.store.load("Excel")["metadata"]["apps"] == []
    assert c._app_map["excel.exe"] == "에디터"
    assert c.save_profile(None, "a/b", [], True) == "bad_name"
    assert c.save_profile(None, "excel", [], True) == "profile_exists"


def test_rename_only_changes_case(c):
    assert c.save_profile("Excel", "EXCEL", [], True) is None
    assert "EXCEL" in c.store.names()


def test_delete_profile_uses_the_recycle_bin(c, monkeypatch):
    moved = []

    def trash(path):
        moved.append(path)
        c.store.path("VS Code").unlink()
        return True
    monkeypatch.setattr(module.QFile, "moveToTrash", trash)
    c.delete_profile("VS Code")
    assert moved and c.profile in c.store.names()


def test_broken_profile_is_not_overwritten(c):
    path = c.store.path("Broken")
    path.write_text("{ broken")
    c.open_profile("Broken")
    assert c.profile is None and c.errors
    assert not c.set_note("a", "b") and path.read_text() == "{ broken"


@pytest.mark.parametrize("combo, ok", [("ctrl+shift+f1", True), ("", True), ("f1", False), ("ctrl+mouse1", False)])
def test_hotkey_registration(c, combo, ok):
    c.settings["hotkey_overlay"] = combo
    c.register_hotkeys()
    assert ("hotkey_overlay" not in c.failed_hotkeys) == ok


def test_taken_hotkey_is_reported(c, monkeypatch):
    monkeypatch.setattr(winapi, "register_hotkey", lambda *a: False)
    c.register_hotkeys()
    assert c.failed_hotkeys == {"hotkey_overlay", "hotkey_add"}


def test_clicked_modifier_does_not_reveal_typing_elsewhere(c):
    c.toggle_virtual("ctrl")
    for key in "secret":
        c.on_press(key, 1)
        c.on_release(key)
    assert not c.pressed and c.last_combo == ""


def test_held_note_key_does_not_reveal_other_letters(c):
    c.set_note("e", "x")
    c.set_note("shift", "y")
    c.on_press("e", 1)
    c.on_press("x", 1)
    c.on_press("shift_l", 1)
    c.on_press("p", 1)
    assert set(c.pressed) == {"e", "shift_l"}


def test_fast_shortcuts_show_the_last_one(c):
    for key in ("ctrl_l", "p", "s"):
        c.on_press(key, 1)
    assert c.last_combo == "ctrl+s"
    c.on_press("q", 1)
    assert c.last_combo == "ctrl+q"


def test_swapping_hotkeys(c, monkeypatch):
    used = {}

    def register(hotkey_id, mods, vk):
        if (tuple(mods), vk) in used.values():
            return False
        used[hotkey_id] = (tuple(mods), vk)
        return True
    monkeypatch.setattr(winapi, "register_hotkey", register)
    monkeypatch.setattr(winapi, "unregister_hotkey", lambda i: used.pop(i, None))
    c.register_hotkeys()
    c.set_setting("hotkey_overlay", "ctrl+shift+f2")
    assert c.failed_hotkeys
    c.set_setting("hotkey_add", "ctrl+shift+f3")
    assert not c.failed_hotkeys and len(used) == 2


def test_failed_undo_can_be_repeated(c, monkeypatch):
    c.set_note("f9", "one")
    c.set_note("f9", "two")
    with monkeypatch.context() as m:
        def fail(*a):
            raise PermissionError("locked")
        m.setattr(c.store, "save", fail)
        c.undo()
    c.undo()
    assert c.shortcuts["f9"]["desc"] == "one"


def test_edits_made_in_the_file_are_kept(c):
    data = c.store.load("VS Code")
    data["shortcuts"]["ctrl+k"] = {"desc": "file"}
    c.store.save("VS Code", data)
    c.set_note("f9", "x")
    assert c.shortcuts["ctrl+k"]["desc"] == "file" and "f9" in c.shortcuts


def test_unreadable_profile_is_reported_once_when_switching(c):
    c.store.path("Windows").write_text("{")
    for app in ("a.exe", "b.exe", "c.exe"):
        follow(c, app)
    assert c.profile == "VS Code" and not c.errors
    assert [m for m in c.messages if m[0].startswith("bad_profile")] == [("bad_profile|Windows", False)]


def test_start_with_unreadable_last_profile(c):
    c.settings["last_profile"] = "VS Code"
    c.store.path("VS Code").write_text("{")
    again = module.Controller(c.store)
    assert again.profile and again.profile != "VS Code" and again.unreadable == {"VS Code"}


def test_settings_follow_the_current_app(c):
    c.settings["auto_switch"] = False
    follow(c, "excel.exe")
    c.set_setting("auto_switch", True)
    assert c.profile == "Excel"


def test_import_keeps_links_and_can_be_undone(c):
    c.import_profile("VS Code", {"metadata": {"apps": [], "detect_keys": True}, "shortcuts": {"f1": {"desc": "n"}}})
    assert c.data["metadata"]["apps"] == ["Code.exe"] and set(c.shortcuts) == {"f1"}
    c.undo()
    assert "ctrl+p" in c.shortcuts
    c.import_profile("팀", {"metadata": {"apps": ["chrome.exe"], "detect_keys": True}, "shortcuts": {}})
    assert c.data["metadata"]["apps"] == [] and c.messages[-1][0].startswith("imported_unlinked|팀|chrome.exe")


def test_hold_ends_with_the_real_key(c):
    c.settings["hold_ms"] = 500
    c.toggle_virtual("ctrl")
    c.on_press("ctrl_l", 1)
    c._start_hold()
    c.on_release("ctrl_l")
    assert not c._holding


def test_letter_chords_work_in_other_apps(c):
    c.set_note("q+w", "x")
    for first, second in ("qw", "wq"):
        c.clear_keys()
        c.last_combo = ""
        c.on_press(first, 1)
        c.on_press(second, 1)
        assert c.last_combo == "q+w"


def test_unchanged_save_offers_no_undo(c):
    c.set_note("f9", "x")
    c.set_note("f9", "x")
    assert c.messages[-1] == ("saved|f9", False) and len(c._undo) == 1


def test_switching_works_again_after_a_failed_read(c):
    good = c.store.path("Excel").read_text("utf-8")
    c.store.path("Excel").write_text("{")
    follow(c, "excel.exe")
    assert c.profile == "VS Code"
    c.store.path("Excel").write_text(good, "utf-8")
    follow(c, "excel.exe")
    assert c.profile == "Excel"


def test_undo_of_import_restores_links(c):
    c.import_profile("VS Code", {"metadata": {"apps": ["Cursor.exe"], "detect_keys": False}, "shortcuts": {}})
    c.undo()
    assert c._app_map["code.exe"] == "VS Code" and "cursor.exe" not in c._app_map
    assert c.data["metadata"]["detect_keys"] and "ctrl+p" in c.shortcuts


def test_undo_respects_edits_made_in_the_file(c):
    c.set_note("f9", "x")
    data = c.store.load("VS Code")
    data["shortcuts"]["ctrl+k"] = {"desc": "file"}
    c.store.save("VS Code", data)
    path = c.store.path("VS Code")
    good = path.read_text("utf-8")
    path.write_text("{ broken")
    c.undo()
    assert path.read_text() == "{ broken" and c.errors
    path.write_text(good, "utf-8")
    c.undo()
    assert "f9" not in c.shortcuts and "ctrl+k" in c.shortcuts


def test_unreadable_last_profile_stays_the_last_profile(c):
    c.settings["last_profile"] = "VS Code"
    c.store.path("VS Code").write_text("{")
    module.Controller(c.store)
    assert c.settings["last_profile"] == "VS Code"


def test_ctrl_chord_does_not_reveal_plain_letters(c):
    c.set_note("ctrl+k+s", "x")
    for key in "ks":
        c.on_press(key, 1)
    assert not c.pressed


def test_alt_is_not_ignored_in_a_ctrl_profile(c):
    c.open_profile("PowerPoint")
    c.on_press("alt_l", 1)
    c.on_press("f5", 1)
    assert c.last_combo == "alt+f5"
