import json

import pytest

from smv import store
from smv.store import Store, is_valid_name, load_layout, read_profile, write_json


def test_samples_are_valid_and_seeded_once(folder):
    first = Store()
    assert {"VS Code", "Windows", "Excel"} <= set(first.names())
    for name in first.names():
        data = first.load(name)
        assert data["shortcuts"] and data["metadata"]["apps"]
        assert set(json.loads(first.path(name).read_text("utf-8"))["shortcuts"]) == set(data["shortcuts"])
    first.path("Excel").unlink()
    assert "Excel" not in Store().names()


def test_samples_link_each_app_once(folder):
    s = Store()
    apps = [a.lower() for n in s.names() for a in s.load(n)["metadata"]["apps"]]
    assert len(apps) == len(set(apps))


def test_old_profile_files_still_open(tmp_path):
    path = tmp_path / "old.json"
    path.write_text('{"metadata": {"app_name": "x"}, "shortcuts": []}', encoding="utf-8")
    assert read_profile(path)["shortcuts"] == {}
    path.write_text('\ufeff{"shortcuts": {"shift+ctrl+p": {"desc": "명령"}}}', encoding="utf-8")
    assert read_profile(path)["shortcuts"] == {"ctrl+shift+p": {"desc": "명령"}}


@pytest.mark.parametrize("text", ["[]", "{", '{"shortcuts": {"a": "b"}}', "[" * 200000, "",
                                  '{"shortcuts": {"a": {"desc": "\\ud83d"}}}'])
def test_bad_profile(tmp_path, text):
    path = tmp_path / "bad.json"
    path.write_text(text, encoding="utf-8")
    with pytest.raises(ValueError):
        read_profile(path)


@pytest.mark.parametrize("name, ok", [("포토샵 v1.0", True), ("a/b", False), ("a:b", False), ("con", False),
                                      ("nul.txt", False), ("x.", False), (" x", False), ("", False)])
def test_names(name, ok):
    assert is_valid_name(name) == ok


def test_failed_write_keeps_old_file(tmp_path, monkeypatch):
    path = tmp_path / "a.json"
    write_json(path, {"a": 1})

    def fail(*a):
        raise PermissionError("locked")
    monkeypatch.setattr(store.os, "replace", fail)
    with pytest.raises(OSError):
        write_json(path, {"a": 2})
    assert json.loads(path.read_text()) == {"a": 1} and list(tmp_path.iterdir()) == [path]


@pytest.mark.parametrize("text", ["{", "[]", '{"text_size": "big", "overlay_pos": ["a", 1], "window_size": [1]}'])
def test_broken_settings_fall_back(folder, text):
    folder.mkdir(parents=True)
    (folder / "settings.json").write_text(text)
    s = Store().settings
    assert s["text_size"] == 100 and s["overlay_pos"] is None and s["window_size"] is None


def test_settings_do_not_leak_between_stores(folder):
    Store().settings["seeded"].append("x")
    assert store.DEFAULTS["seeded"] == []


@pytest.mark.parametrize("name", ["87key", "104key"])
def test_layouts(folder, name):
    keys = load_layout(name)
    assert len(keys) == int(name[:-3])
    boxes = [(x, y, x + w, y + h) for _, x, y, w, h in keys]
    for i, a in enumerate(boxes):
        for b in boxes[i + 1:]:
            assert a[2] <= b[0] + 1e-6 or b[2] <= a[0] + 1e-6 or a[3] <= b[1] + 1e-6 or b[3] <= a[1] + 1e-6


@pytest.mark.parametrize("text", ["[1]", '[["A", {"x": null}]]', "{", "[]"])
def test_bad_layout(folder, text):
    (folder / "layouts").mkdir(parents=True)
    (folder / "layouts" / "mine.json").write_text(text)
    assert "mine" in store.layouts()
    with pytest.raises(ValueError):
        load_layout("mine")


def test_broken_settings_are_kept_and_samples_stay_deleted(folder):
    Store().path("Excel").unlink()
    (folder / "settings.json").write_text('{"hotkey_overlay": "ctrl+f9"')
    s = Store()
    assert "Excel" not in s.names() and (folder / "settings.json.bad").exists()
    s.save_settings()
    assert "Excel" not in Store().names()


def test_locked_settings_are_not_overwritten(folder, monkeypatch):
    first = Store()
    first.settings["hotkey_overlay"] = "ctrl+f9"
    first.save_settings()

    def locked(self):
        raise PermissionError("locked")
    with monkeypatch.context() as m:
        m.setattr(Store, "_read_settings", locked)
        second = Store()
        second.settings["text_size"] = 200
        second.save_settings()
    assert Store().settings["hotkey_overlay"] == "ctrl+f9"
