import json
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROFILE_DIR = os.path.join(BASE_DIR, "profiles")

INVALID_CHARS = set('<>:"/\\|?*')
RESERVED_NAMES = {"con", "prn", "aux", "nul"} | {f"{p}{i}" for p in ("com", "lpt") for i in range(1, 10)}


def profile_path(name):
    return os.path.join(PROFILE_DIR, f"{name}.json")


def is_valid_name(name):
    if not name or name != name.strip() or name.endswith("."):
        return False
    if any(c in INVALID_CHARS or ord(c) < 32 for c in name):
        return False
    return name.split(".")[0].strip().lower() not in RESERVED_NAMES


def get_profiles():
    os.makedirs(PROFILE_DIR, exist_ok=True)
    return sorted(f[:-5] for f in os.listdir(PROFILE_DIR) if f.endswith(".json"))


def read_profile(path):
    """프로필 파일을 읽는다. 프로필 형식이 아니면 ValueError, 읽을 수 없으면 OSError가 난다."""
    with open(path, "r", encoding="utf-8-sig") as f:
        try:
            data = json.load(f)
        except RecursionError:
            raise ValueError("not a profile")
    if not isinstance(data, dict):
        raise ValueError("not a profile")
    # 새로 만든 프로필은 shortcuts가 빈 목록으로 저장되어 있을 수 있다.
    shortcuts = data.get("shortcuts") or {}
    if not isinstance(shortcuts, dict) or not all(
            isinstance(v, dict) and isinstance(v.get("desc", ""), str) for v in shortcuts.values()):
        raise ValueError("not a profile")
    data["shortcuts"] = shortcuts
    json.dumps(data, ensure_ascii=False).encode("utf-8")  # 저장할 수 없는 글자가 있으면 ValueError
    return data


def write_profile(path, data):
    # 쓰다가 실패해도 원래 파일이 남도록 임시 파일에 쓴 뒤 바꾼다.
    content = json.dumps(data, indent=4, ensure_ascii=False).encode("utf-8")
    temp_path = path + ".tmp"
    try:
        with open(temp_path, "wb") as f:
            f.write(content)
        os.replace(temp_path, path)
    except OSError:
        if os.path.exists(temp_path):
            os.remove(temp_path)
        raise


def create_profile(name):
    if os.path.exists(profile_path(name)):
        return False
    write_profile(profile_path(name), {"metadata": {"app_name": name}, "shortcuts": {}})
    return True


def delete_profile(name):
    if os.path.exists(profile_path(name)):
        os.remove(profile_path(name))
        return True
    return False
