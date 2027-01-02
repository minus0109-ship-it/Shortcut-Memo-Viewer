"""프로필과 설정을 사용자 폴더에 저장한다."""
import copy
import json
import os
import sys
import time
from pathlib import Path

from .keys import normalize_combo

APP_NAME = "ShortcutMemoViewer"
RESOURCE_DIR = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))

INVALID_CHARS = set('<>:"/\\|?*')
RESERVED_NAMES = {"con", "prn", "aux", "nul"} | {f"{p}{i}" for p in ("com", "lpt") for i in range(1, 10)}

DEFAULTS = {
    "lang": "", "theme": "system", "text_size": 100, "layout": "87key",
    "auto_switch": True, "fallback_profile": "Windows", "last_profile": "",
    "hotkey_overlay": "ctrl+shift+f1", "hotkey_add": "ctrl+shift+f2",
    "hold_ms": 0, "show_all_keys": False, "close_to_tray": True, "tray_notice_shown": False,
    "overlay_view": "keyboard", "overlay_opacity": 95, "overlay_click_through": False,
    "overlay_width": 900, "overlay_pos": None, "overlay_list_size": None, "window_size": None,
    "base_color": "", "press_color": "", "saved_color": "", "multi_color": "",
    "seeded": [],
}


def data_dir():
    override = os.environ.get("SMV_DATA_DIR")
    if override:
        return Path(override)
    if sys.platform == "win32":
        return Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData/Local") / APP_NAME
    if sys.platform == "darwin":
        return Path.home() / "Library/Application Support" / APP_NAME
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / APP_NAME


def write_json(path, data):
    """쓰다가 실패해도 원래 파일이 남도록 임시 파일에 쓴 뒤 바꾼다."""
    content = json.dumps(data, indent=4, ensure_ascii=False).encode("utf-8")
    temp = Path(f"{path}.tmp")
    try:
        temp.write_bytes(content)
        os.replace(temp, path)
    except OSError:
        temp.unlink(missing_ok=True)
        raise


def read_text(path):
    """백신 등이 잠깐 잡고 있으면 조금 뒤 다시 읽는다."""
    for attempt in range(5):
        try:
            return Path(path).read_text(encoding="utf-8-sig")
        except PermissionError:
            if attempt == 4:
                raise
            time.sleep(0.1)


def read_profile(path):
    """프로필 형식이 아니면 ValueError, 읽을 수 없으면 OSError가 난다."""
    try:
        data = json.loads(read_text(path))
        json.dumps(data, ensure_ascii=False).encode("utf-8")
    except RecursionError:
        raise ValueError("not a profile")
    if not isinstance(data, dict):
        raise ValueError("not a profile")
    raw = data.get("shortcuts") or {}
    if not isinstance(raw, dict) or not all(
            isinstance(v, dict) and isinstance(v.get("desc", ""), str) for v in raw.values()):
        raise ValueError("not a profile")
    shortcuts = {}
    for combo, info in raw.items():
        combo = normalize_combo(combo)
        if combo:
            shortcuts.setdefault(combo, info)
    meta = data.get("metadata") if isinstance(data.get("metadata"), dict) else {}
    apps = meta.get("apps")
    meta["apps"] = [a for a in apps if isinstance(a, str) and a] if isinstance(apps, list) else []
    meta["detect_keys"] = meta.get("detect_keys") is not False
    return {**data, "metadata": meta, "shortcuts": shortcuts}


def is_valid_name(name):
    if not name or name != name.strip() or name.endswith(".") or len(name) > 100:
        return False
    if any(c in INVALID_CHARS or ord(c) < 32 for c in name):
        return False
    return name.split(".")[0].strip().lower() not in RESERVED_NAMES


class Store:
    def __init__(self, folder=None):
        self.folder = Path(folder) if folder else data_dir()
        self.profiles_dir = self.folder / "profiles"
        self.settings_path = self.folder / "settings.json"
        self.profiles_dir.mkdir(parents=True, exist_ok=True)
        self.can_save_settings = True
        self.settings = self._load_settings()
        self._seed()

    # 설정
    def _load_settings(self):
        settings = copy.deepcopy(DEFAULTS)
        try:
            loaded = json.loads(self._read_settings())
            if not isinstance(loaded, dict):
                raise ValueError("not settings")
        except FileNotFoundError:
            return settings
        except (OSError, ValueError, RecursionError) as e:
            if isinstance(e, OSError):
                self.can_save_settings = False      # 잠시 못 읽은 설정을 기본값으로 덮어쓰지 않는다.
            else:
                try:
                    os.replace(self.settings_path, self.folder / "settings.json.bad")
                except OSError:
                    self.can_save_settings = False
            if self.names():
                # 쓰던 폴더이므로 지운 예시를 다시 넣지 않는다.
                settings["seeded"] = [p.stem for p in (RESOURCE_DIR / "profiles").glob("*.json")]
            return settings
        for key, default in DEFAULTS.items():
            value = loaded.get(key, settings[key])
            # 손으로 고친 파일에 다른 종류의 값이 있으면 기본값을 쓴다.
            if default is None or type(value) is type(default):
                settings[key] = value
        for key in ("overlay_pos", "overlay_list_size", "window_size"):
            value = settings[key]
            if not (isinstance(value, list) and len(value) == 2
                    and all(type(v) is int and abs(v) < 100000 for v in value)):
                settings[key] = None
        settings["seeded"] = [n for n in settings["seeded"] if isinstance(n, str)]
        return settings

    def _read_settings(self):
        return read_text(self.settings_path)

    def save_settings(self):
        if self.can_save_settings:
            write_json(self.settings_path, self.settings)

    def _seed(self):
        """예시 프로필을 처음 한 번만 넣는다. 지운 예시는 다시 생기지 않는다."""
        seeded = set(self.settings["seeded"])
        fresh = sorted(p for p in (RESOURCE_DIR / "profiles").glob("*.json") if p.stem not in seeded)
        for source in fresh:
            dest = self.path(source.stem)
            if not dest.exists():
                try:
                    write_json(dest, read_profile(source))
                except (OSError, ValueError):
                    continue
            self.settings["seeded"].append(source.stem)
        if fresh:
            try:
                self.save_settings()
            except OSError:
                pass

    # 프로필
    def path(self, name):
        return self.profiles_dir / f"{name}.json"

    def names(self):
        return sorted((p.stem for p in self.profiles_dir.glob("*.json")), key=str.lower)

    def existing_name(self, name):
        """Windows는 대소문자를 구분하지 않으므로 이미 있는 이름의 표기를 돌려준다."""
        return next((n for n in self.names() if n.lower() == name.lower()), None)

    def load(self, name):
        return read_profile(self.path(name))

    def save(self, name, data):
        write_json(self.path(name), data)

    def app_map(self):
        """{실행 파일 이름(소문자): 프로필 이름}"""
        result = {}
        for name in self.names():
            try:
                apps = self.load(name)["metadata"]["apps"]
            except (OSError, ValueError):
                continue
            for app in apps:
                result.setdefault(app.lower(), name)
        return result


def layouts():
    folders = (RESOURCE_DIR / "layouts", data_dir() / "layouts")
    return sorted({p.stem for folder in folders for p in folder.glob("*.json")})


def load_layout(name):
    """배열 파일을 (이름, x, y, 너비, 높이) 목록으로 바꾼다."""
    path = data_dir() / "layouts" / f"{name}.json"
    if not path.exists():
        path = RESOURCE_DIR / "layouts" / f"{name}.json"
    try:
        rows = json.loads(path.read_text(encoding="utf-8-sig"))
        keys, y = [], 0.0
        for row in rows:
            x, w, h = 0.0, 1.0, 1.0
            for item in row:
                if isinstance(item, dict):
                    x += float(item.get("x", 0))
                    y += float(item.get("y", 0))
                    w, h = float(item.get("w", 1)), float(item.get("h", 1))
                elif isinstance(item, str):
                    keys.append((item, x, y, w, h))
                    x, w, h = x + w, 1.0, 1.0
            y += 1.0
    except (TypeError, AttributeError, RecursionError) as e:
        raise ValueError("not a layout") from e
    if not keys:
        raise ValueError("not a layout")
    return keys
