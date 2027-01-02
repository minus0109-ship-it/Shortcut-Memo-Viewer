import sys

import pytest
from pynput import keyboard

from smv import keys

NOTES = {c: {"desc": c} for c in ("f2", "f12", "ctrl+p", "ctrl+s", "ctrl+shift+p", "q+w")}


@pytest.mark.parametrize("combo, names", [
    ("f5", ["f5"]), ("ctrl+shift+p", ["ctrl", "shift", "p"]), ("+", ["+"]), ("ctrl++", ["ctrl", "+"]), ("", [])])
def test_split(combo, names):
    assert keys.split_combo(combo) == names


def test_normalize_and_text():
    assert keys.normalize_combo("P + Shift+ctrl_l") == "ctrl+shift+p"
    assert keys.normalize_combo("shift+ctrl++") == "ctrl+shift++"
    assert keys.combo_text("ctrl+alt+shift+win+p") == "Win+Ctrl+Alt+Shift+P"
    assert keys.combo_text("ctrl+mouse2", "en") == "Ctrl+Right click"
    assert keys.combo_text("alt+pgdn") == "Alt+PgDn"


def test_lookup_prefers_longest():
    assert keys.lookup(NOTES, {"ctrl", "shift", "p"}) == "ctrl+shift+p"
    assert keys.lookup(NOTES, {"ctrl", "p"}) == "ctrl+p"
    assert keys.lookup(NOTES, {"ctrl"}) == ""


def test_guide():
    assert keys.guide(NOTES, set()) == {"f2": "f2", "f12": "f12"}
    assert keys.guide(NOTES, {"ctrl"}) == {"p": "ctrl+p", "s": "ctrl+s", "shift": None}
    assert keys.guide(NOTES, {"ctrl", "shift"}) == {"p": "ctrl+shift+p"}
    assert keys.guide(NOTES, {"q"}) == {"w": "q+w", "f2": "f2", "f12": "f12"}


def test_guide_keeps_description_in_any_order():
    notes = {"ctrl+shift+p": {"desc": "b"}, "ctrl+p": {"desc": "a"}}
    assert keys.guide(notes, {"ctrl"})["p"] == "a"


def test_lookup_needs_the_same_modifiers_and_the_new_key():
    notes = {c: {"desc": c} for c in ("ctrl+c", "ctrl+v", "f2", "e")}
    assert keys.lookup(notes, {"ctrl", "shift", "c"}, "c") == ""
    assert keys.lookup(notes, {"ctrl", "f2"}, "f2") == ""
    assert keys.lookup(notes, {"ctrl", "c", "v"}, "v") == "ctrl+v"
    assert keys.lookup(notes, {"e", "x"}, "x") == ""
    assert keys.lookup(notes, {"shift", "e"}, "e") == "e"


def test_game_profile_ignores_held_movement_keys():
    notes = {c: {"desc": c} for c in ("w", "e", "ctrl", "shift+e")}
    assert keys.guide(notes, {"w"}) == {"e": "e", "ctrl": "ctrl"}
    assert keys.guide(notes, {"ctrl", "w"})["e"] == "e"
    assert keys.guide(notes, {"shift"}) == {"w": "w", "e": "shift+e", "ctrl": "ctrl"}
    assert keys.lookup(notes, {"ctrl", "w", "e"}, "e") == "e"
    assert keys.lookup(notes, {"w", "ctrl"}, "ctrl") == "ctrl"
    assert keys.lookup(notes, {"shift", "e"}, "e") == "shift+e"
    assert set(keys.search(notes, "", {"shift"})) == set(notes)


def test_search():
    notes = {"ctrl+p": {"desc": "파일 열기"}, "f12": {"desc": "정의"}, "f2": {"desc": "이름"},
             "ctrl+shift+p": {"desc": "명령", "pin": True}}
    assert keys.search(notes, "") == ["ctrl+shift+p", "f2", "f12", "ctrl+p"]
    assert keys.search(notes, "파일") == ["ctrl+p"]
    assert keys.search(notes, "Ctrl+Shift") == ["ctrl+shift+p"]
    assert keys.search(notes, "", {"ctrl"}) == ["ctrl+shift+p", "ctrl+p"]


@pytest.mark.skipif(sys.platform != "win32", reason="Windows key codes")
@pytest.mark.parametrize("vk, char, name", [
    (0x50, None, "p"), (0x50, "\x10", "p"), (0x50, "ㅔ", "p"), (0xBF, None, "/"), (0x6B, None, "+"),
    (0x61, None, "1"), (0x15, None, "hangul"), (0x19, None, "hanja"), (0xA5, None, "alt_r")])
def test_event_name_uses_key_code(vk, char, name):
    assert keys.event_name(keyboard.KeyCode(vk=vk, char=char)) == name


def test_event_name_of_special_keys():
    k = keyboard.Key
    found = [keys.base_key(keys.event_name(x)) for x in (
        k.ctrl_l, k.shift, k.shift_r, k.alt_gr, k.cmd, k.page_up, k.esc, k.space, k.caps_lock, k.num_lock, k.f12)]
    assert found == ["ctrl", "shift", "shift", "alt", "win", "pgup", "esc", "space", "caps lock", "num lock", "f12"]


def test_unused_ctrl_is_ignored_even_with_an_alt_combo():
    notes = {c: {"desc": c} for c in ("w", "e", "alt+enter")}
    assert keys.lookup(notes, {"ctrl", "e"}, "e") == "e"
    assert keys.guide(notes, {"ctrl"}) == keys.guide(notes, set())
    assert keys.lookup(notes, {"alt", "e"}, "e") == keys.lookup(notes, {"win", "e"}, "e") == ""
