"""키 이름과 조합. 저장 형식은 "ctrl+shift+p"처럼 소문자 이름을 +로 잇는다."""
import re
import sys

MODIFIERS = ("ctrl", "alt", "shift", "win")
DISPLAY_ORDER = ("win", "ctrl", "alt", "shift")
TOGGLES = {"hangul", "hanja"}         # 글자를 입력하지 않는 한국어 전환 키
SIDES = {f"{m}_{s}" for m in MODIFIERS for s in "lr"}

# 이름: 가상 키 코드. 글자와 숫자는 아래에서 더한다.
VK = {
    "ctrl": 0x11, "alt": 0x12, "shift": 0x10, "win": 0x5B,
    "backspace": 0x08, "tab": 0x09, "enter": 0x0D, "pause": 0x13, "caps lock": 0x14,
    "hangul": 0x15, "hanja": 0x19, "esc": 0x1B, "space": 0x20, "pgup": 0x21, "pgdn": 0x22,
    "end": 0x23, "home": 0x24, "left": 0x25, "up": 0x26, "right": 0x27, "down": 0x28,
    "prtsc": 0x2C, "ins": 0x2D, "del": 0x2E, "menu": 0x5D, "num lock": 0x90, "scrlk": 0x91,
    ";": 0xBA, "=": 0xBB, ",": 0xBC, "-": 0xBD, ".": 0xBE, "/": 0xBF, "`": 0xC0,
    "[": 0xDB, "\\": 0xDC, "]": 0xDD, "'": 0xDE, "*": 0x6A, "+": 0x6B,
}
VK.update({chr(c).lower(): c for c in range(0x41, 0x5B)})
VK.update({str(d): 0x30 + d for d in range(10)})
VK.update({f"f{n}": 0x6F + n for n in range(1, 25)})
MOUSE = ("mouse1", "mouse2", "mouse3", "mouse4", "mouse5")

_VK_NAMES = {vk: name for name, vk in VK.items() if name not in MODIFIERS}
_VK_NAMES.update({0x60 + d: str(d) for d in range(10)})
_VK_NAMES.update({0x6D: "-", 0x6E: ".", 0x6F: "/",
                  0xA2: "ctrl_l", 0xA3: "ctrl_r", 0xA0: "shift_l", 0xA1: "shift_r",
                  0xA4: "alt_l", 0xA5: "alt_r", 0x5B: "win_l", 0x5C: "win_r"})

_PYNPUT_NAMES = {
    "caps_lock": "caps lock", "page_up": "pgup", "page_down": "pgdn", "insert": "ins",
    "delete": "del", "print_screen": "prtsc", "scroll_lock": "scrlk", "num_lock": "num lock",
    "cmd": "win_l", "cmd_l": "win_l", "cmd_r": "win_r", "shift": "shift_l", "alt_gr": "alt_r",
    "ctrl": "ctrl_l", "alt": "alt_l",
}

_DISPLAY = {
    "pgup": "PgUp", "pgdn": "PgDn", "prtsc": "PrtSc", "scrlk": "ScrLk", "caps lock": "Caps Lock",
    "num lock": "Num Lock", "hangul": "한/영", "hanja": "한자",
}
MOUSE_TEXT = {
    "ko": ("왼쪽 클릭", "오른쪽 클릭", "휠 클릭", "옆 버튼 1", "옆 버튼 2"),
    "en": ("Left click", "Right click", "Middle click", "Side button 1", "Side button 2"),
}


def event_vk(key):
    """pynput 키에서 가상 키 코드를 꺼낸다. 없으면 None."""
    vk = getattr(key, "vk", None)
    return vk if vk is not None else getattr(getattr(key, "value", None), "vk", None)


def event_name(key):
    """pynput 키를 앱에서 쓰는 이름으로 바꾼다. 한글 상태나 Ctrl을 누른 상태에서도 같은 이름이 나온다."""
    vk = event_vk(key)
    if sys.platform == "win32" and vk in _VK_NAMES:
        return _VK_NAMES[vk]
    name = (getattr(key, "char", None) or str(key).replace("Key.", "")).lower().strip()
    return _PYNPUT_NAMES.get(name, name)


def base_key(name):
    """왼쪽, 오른쪽 구분을 뗀다. (ctrl_l -> ctrl)"""
    return name[:-2] if name in SIDES else name


STRONG = {"ctrl", "alt", "win"}     # 글자를 입력하지 않는 조합키


def split_combo(combo):
    """"ctrl++"처럼 + 키가 든 조합도 나눈다."""
    return re.findall(r"(?:^|\+)(\+|[^+]+)", combo)


def join_combo(names):
    def order(k):
        return (MODIFIERS.index(k), k) if k in MODIFIERS else (len(MODIFIERS) + (len(k) == 1), k)

    return "+".join(sorted(set(names), key=order))


def normalize_combo(combo):
    return join_combo(base_key(k.strip().lower()) for k in split_combo(combo) if k.strip())


def key_text(name, lang="ko"):
    if name in MOUSE:
        return MOUSE_TEXT.get(lang, MOUSE_TEXT["ko"])[MOUSE.index(name)]
    if name in _DISPLAY:
        return _DISPLAY[name]
    return name.upper() if len(name) == 1 or re.fullmatch(r"f\d+", name) else name.capitalize()


def combo_text(combo, lang="ko"):
    names = split_combo(combo)
    names.sort(key=lambda k: DISPLAY_ORDER.index(k) if k in DISPLAY_ORDER else len(DISPLAY_ORDER))
    return "+".join(key_text(k, lang) for k in names)


def held_modifiers(shortcuts, active):
    """눌린 조합키 가운데 이 프로필에서 뜻이 있는 것.

    게임에서 앉기로 누르고 있는 Ctrl처럼, 이 프로필의 어떤 조합에도 쓰지 않는 Ctrl과 Alt는 무시한다.
    """
    used = {"shift", "win"}
    for combo in shortcuts:
        names = set(split_combo(combo))
        if names - set(MODIFIERS):
            used |= names
    if "ctrl" in used:
        used.add("alt")     # Ctrl 단축키를 쓰는 일반 앱에서는 Alt 조합도 따로 있다.
    return active & set(MODIFIERS) & used


def lookup(shortcuts, active, key=None):
    """눌린 키에 맞는 조합 가운데 가장 긴 것을 찾는다. key를 주면 방금 누른 그 키가 든 조합만 본다.

    Ctrl+Shift+C를 Ctrl+C로 보지 않도록 조합키가 똑같아야 한다. Shift만 누른 때에는 단일 키 메모도 찾는다.
    """
    held = held_modifiers(shortcuts, active)
    ignoring = held != active & set(MODIFIERS)
    best, size = "", 0
    for combo in shortcuts:
        names = set(split_combo(combo))
        mods = names & set(MODIFIERS)
        if not names <= active or len(names) <= size or (key and key not in names):
            continue
        if names == mods:
            fits = ignoring or names == active & set(MODIFIERS)
        else:
            fits = mods == held or (not mods and held == {"shift"})
        if fits:
            best, size = combo, len(names)
    return best


def guide(shortcuts, active):
    """지금 누른 상태에서 이어 누를 수 있는 키를 찾는다.

    {키: 설명 또는 None}을 돌려준다. 그 키 하나만 더 누르면 되는 조합은 설명이 붙고,
    키가 더 필요한 조합은 None이다. 조합키를 누르지 않았으면 단일 키 메모를 계속 보여 준다.
    """
    held = held_modifiers(shortcuts, active)
    active = (active - set(MODIFIERS)) | held
    result, singles = {}, {}
    for combo, info in shortcuts.items():
        names = set(split_combo(combo))
        rest = names - active
        if not rest:
            continue
        if len(names) == 1:
            if held <= {"shift"}:
                singles[combo] = info.get("desc", "")
        elif held <= names if held else active & names:
            for name in rest:
                if len(rest) == 1:
                    result[name] = info.get("desc", "")
                else:
                    result.setdefault(name, None)
    for name, desc in singles.items():
        if result.get(name) is None:
            result[name] = desc
    return result


def search(shortcuts, text, held=frozenset(), lang="ko"):
    """검색어와 누른 조합키에 맞는 조합을 고정한 것부터 돌려준다."""
    words = text.lower().replace("+", " ").split()
    found = []
    for combo, info in shortcuts.items():
        names = split_combo(combo)
        if not held <= set(names) and not (held == {"shift"} and len(names) == 1):
            continue
        target = f"{combo} {combo_text(combo, lang)} {info.get('desc', '')}".lower()
        if all(w in target for w in words):
            found.append(combo)
    def order(combo):
        names = split_combo(combo)
        mods = [m for m in MODIFIERS if m in names]
        # 숫자가 든 이름은 F2, F12 순서가 되게 숫자로 비교한다.
        rest = [[(not part.isdigit(), int(part) if part.isdigit() else 0, part)
                 for part in re.findall(r"\d+|\D+", n)] for n in names if n not in MODIFIERS]
        return not shortcuts[combo].get("pin"), len(mods), mods, rest

    return sorted(found, key=order)
