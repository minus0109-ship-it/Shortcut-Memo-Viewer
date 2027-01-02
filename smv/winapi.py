"""Windows에서만 되는 일. 다른 운영체제에서는 아무것도 하지 않는 값을 돌려준다."""
import os
import subprocess
import sys

IS_WINDOWS = sys.platform == "win32"
WM_HOTKEY = 0x0312
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
# 작업 표시줄이나 Alt+Tab 화면은 사용자가 쓰는 앱으로 보지 않는다.
SHELL_CLASSES = {"Shell_TrayWnd", "Shell_SecondaryTrayWnd", "Progman", "WorkerW", "MultitaskingViewFrame",
                 "XamlExplorerHostIslandWindow", "ForegroundStaging", "TaskSwitcherWnd",
                 "TopLevelWindowForOverflowXamlIsland", "NotifyIconOverflowWindow"}
SHELL_APPS = {"searchhost.exe", "searchapp.exe", "startmenuexperiencehost.exe", "shellexperiencehost.exe",
              "lockapp.exe"}

if IS_WINDOWS:
    import ctypes
    import winreg
    from ctypes import wintypes

    user32 = ctypes.WinDLL("user32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)
    user32.GetForegroundWindow.restype = wintypes.HWND
    user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    user32.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    user32.GetAsyncKeyState.restype = ctypes.c_short
    user32.RegisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int, wintypes.UINT, wintypes.UINT]
    user32.UnregisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int]
    kernel32.OpenProcess.restype = wintypes.HANDLE
    kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel32.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR,
                                                    ctypes.POINTER(wintypes.DWORD)]
    advapi32.OpenProcessToken.argtypes = [wintypes.HANDLE, wintypes.DWORD, ctypes.POINTER(wintypes.HANDLE)]


def process_info(pid):
    """(실행 파일 이름, 키를 읽을 수 없는 높은 권한인지)"""
    handle = kernel32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
    if not handle:
        return "", False
    try:
        buffer = ctypes.create_unicode_buffer(32768)
        size = wintypes.DWORD(len(buffer))
        name = ""
        if kernel32.QueryFullProcessImageNameW(handle, 0, buffer, ctypes.byref(size)):
            name = os.path.basename(buffer.value)
        token = wintypes.HANDLE()
        if advapi32.OpenProcessToken(handle, 0x0008, ctypes.byref(token)):  # TOKEN_QUERY
            kernel32.CloseHandle(token)
            return name, False
        return name, ctypes.get_last_error() == 5  # 접근 거부
    finally:
        kernel32.CloseHandle(handle)


def foreground_app():
    """앞에 있는 앱의 (실행 파일 이름, 높은 권한인지). 이 앱이거나 알 수 없으면 None."""
    if not IS_WINDOWS:
        return None
    window = user32.GetForegroundWindow()
    if not window:
        return None
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(window, ctypes.byref(pid))
    if pid.value == os.getpid():
        return None
    name = ctypes.create_unicode_buffer(256)
    user32.GetClassNameW(window, name, 256)
    if name.value in SHELL_CLASSES:
        return None
    exe, elevated = process_info(pid.value)
    return (exe, elevated) if exe and exe.lower() not in SHELL_APPS else None


def is_key_down(vk):
    """키가 실제로 눌려 있는지. 알 수 없으면 눌린 것으로 본다."""
    if not IS_WINDOWS or vk is None:
        return True
    return bool(user32.GetAsyncKeyState(vk) & 0x8000)


def register_hotkey(hotkey_id, modifiers, vk):
    if not IS_WINDOWS:
        return False
    flags = {"alt": 1, "ctrl": 2, "shift": 4, "win": 8}
    return bool(user32.RegisterHotKey(None, hotkey_id, sum(flags[m] for m in modifiers) | 0x4000, vk))


def unregister_hotkey(hotkey_id):
    if IS_WINDOWS:
        user32.UnregisterHotKey(None, hotkey_id)


def hotkey_from_message(message):
    """Qt가 넘긴 MSG 주소에서 단축키 번호를 꺼낸다. 단축키가 아니면 None."""
    msg = wintypes.MSG.from_address(int(message))
    return msg.wParam if msg.message == WM_HOTKEY else None


def start_command():
    if getattr(sys, "frozen", False):
        return subprocess.list2cmdline([sys.executable, "--tray"])
    python = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    main = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "main.py")
    return subprocess.list2cmdline([python, main, "--tray"])


def autostart_enabled(name):
    if not IS_WINDOWS:
        return False
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
            return winreg.QueryValueEx(key, name)[0] == start_command()
    except OSError:
        return False


def refresh_autostart(name):
    """새 폴더에 푼 새 버전을 켜면, 켜 둔 자동 시작도 이 실행 파일로 바꾼다. 꺼져 있으면 그대로 둔다."""
    if not IS_WINDOWS or not getattr(sys, "frozen", False) or os.environ.get("SMV_DATA_DIR"):
        return
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
            current = winreg.QueryValueEx(key, name)[0]
        if current != start_command():
            set_autostart(name, True)
    except OSError:
        pass


def set_autostart(name, enabled):
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
        if enabled:
            winreg.SetValueEx(key, name, 0, winreg.REG_SZ, start_command())
        else:
            try:
                winreg.DeleteValue(key, name)
            except FileNotFoundError:
                pass
