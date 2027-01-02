"""화면 문구. 코드에서는 tr("키")로 쓴다."""
import locale
import os

_lang = "ko"

TEXT = {
    "app": ("단축키 메모 뷰어", "Shortcut Memo Viewer"),
    "search": ("단축키나 설명으로 찾기 (Ctrl+F)", "Search shortcuts or notes (Ctrl+F)"),
    "add": ("메모 추가", "Add note"),
    "add_tip": ("메모 추가 (Ctrl+N)", "Add note (Ctrl+N)"),
    "edit": ("고치기", "Edit"),
    "edit_title": ("메모 고치기", "Edit note"),
    "delete": ("삭제", "Delete"),
    "pin": ("위에 고정", "Pin to top"),
    "unpin": ("고정 풀기", "Unpin"),
    "pause": ("일시 정지", "Pause"),
    "resume": ("키 읽기 계속", "Resume"),
    "pause_tip": ("키 읽기를 잠시 멈춥니다", "Stop reading keys for now"),
    "settings": ("설정", "Settings"),
    "guide": ("안내 창", "Guide"),
    "guide_tip": ("다른 프로그램 위에 안내 창을 띄웁니다 ({0})", "Show the guide over other programs ({0})"),
    "manage": ("관리", "Manage"),
    "profile_menu": ("프로필", "Profile"),
    "new_profile": ("새 프로필…", "New profile…"),
    "profile_options": ("프로필 설정…", "Profile settings…"),
    "import": ("가져오기…", "Import…"),
    "export": ("내보내기…", "Export…"),
    "delete_profile": ("프로필 삭제…", "Delete profile…"),
    "open_folder": ("메모 폴더 열기", "Open notes folder"),
    "undo": ("되돌리기", "Undo"),
    "no_profile": ("프로필 없음", "No profile"),
    "start_hint": ("키를 눌러 보세요. 화면의 Ctrl이나 Shift를 클릭해도 됩니다.",
                   "Press a key, or click Ctrl or Shift on the keyboard below."),
    "empty": ("아직 메모가 없습니다.\n'메모 추가'를 누르거나 키보드에서 키를 클릭하세요.",
              "No notes yet.\nClick 'Add note' or any key on the keyboard."),
    "empty_no_profile": ("프로필이 없습니다.\n'관리 > 새 프로필'에서 먼저 만들어 주세요.",
                         "No profiles yet.\nCreate one from Manage > New profile."),
    "none_with": ("{0} 단축키 메모가 없습니다.", "No notes with {0}."),
    "mod_notes": ("{0}을(를) 누른 메모 보기", "Show notes with {0}"),
    "link_keeps_on": ("이 프로필은 키 읽기가 켜져 있습니다. 연결해도 켜진 채로 있으며 '관리 > 프로필 설정'에서 끌 수 있습니다.",
                      "Key reading is on in that profile and stays on. You can turn it off in Manage > Profile settings."),
    "link_keeps_off": ("이 프로필은 키 읽기가 꺼져 있습니다. 연결해도 꺼진 채로 있으며 '관리 > 프로필 설정'에서 켤 수 있습니다.",
                       "Key reading is off in that profile and stays off. You can turn it on in Manage > Profile settings."),
    "key_add": ("{0}에 새로 추가…", "Add a note for {0}…"),
    "not_found": ("찾는 메모가 없습니다.", "Nothing found."),
    "no_note": ("{0}: 메모 없음", "{0}: no note"),
    "status_paused": ("일시 정지됨. 키를 읽지 않습니다.", "Paused. Keys are not being read."),
    "status_elevated": ("{0}: 관리자 권한 창이라 키를 읽을 수 없습니다.",
                        "{0} runs as administrator, so its keys cannot be read."),
    "status_profile_off": ("{0}: 이 프로필에서는 키를 읽지 않습니다.", "{0}: key reading is off for this profile."),
    "off_hint": ("화면의 Ctrl이나 Shift를 클릭하면 메모를 볼 수 있습니다.",
                 "Click Ctrl or Shift on the keyboard to see the notes."),
    "off_hint_profile": ("'관리 > 프로필 설정'에서 켤 수 있습니다. 화면의 Ctrl이나 Shift를 클릭해도 메모가 보입니다.",
                         "Turn it on in Manage > Profile settings, or click Ctrl or Shift to see the notes."),
    "status_app": ("지금 쓰는 앱: {0}", "Current app: {0}"),
    "status_unlinked": ("{0}: 연결된 프로필 없음", "{0}: no linked profile"),
    "link_app": ("이 앱에 프로필 연결", "Link a profile"),
    "link_to": ("'{0}' 프로필에 연결", "Link to '{0}'"),
    "make_profile": ("{0} 프로필 만들기", "Create a profile for {0}"),
    "saved": ("{0} 저장함", "Saved {0}"),
    "deleted": ("{0} 삭제함", "Deleted {0}"),
    "undone": ("{0}: {1} 되돌림", "{0}: {1} undone"),
    "undone_profile": ("'{0}' 프로필을 이전 내용으로 되돌렸습니다.", "Restored the earlier '{0}' profile."),
    "linked": ("{0}을(를) '{1}' 프로필에 연결했습니다.", "Linked {0} to '{1}'."),
    "imported": ("'{0}' 프로필을 가져왔습니다.", "Imported '{0}'."),
    "imported_unlinked": ("'{0}' 프로필을 가져왔습니다. {1}은(는) 이미 다른 프로필에 연결되어 있어 연결하지 않았습니다.",
                          "Imported '{0}'. {1} stays linked to another profile."),
    "links_moved": ("앱 연결을 '{0}' 프로필에서 '{1}' 프로필로 옮겼습니다.", "Moved the app link from '{0}' to '{1}'."),
    "hotkey_failed": ("{0}: 다른 프로그램이 쓰고 있어 동작하지 않습니다. 설정에서 바꿔 주세요.",
                      "{0} is used by another program and does not work here. Change it in Settings."),
    "start_failed": ("시작하지 못했습니다.\n{0}\n\n데이터 폴더: {1}", "Could not start.\n{0}\n\nData folder: {1}"),
    # 단축키 편집 창
    "press_here": ("여기를 클릭하고 단축키를 누르세요", "Click here and press the shortcut"),
    "press_now": ("지금 단축키를 누르세요…", "Press the shortcut now…"),
    "keys": ("단축키", "Shortcut"),
    "pick": ("직접 고르기", "Or choose"),
    "no_key": ("(키 선택)", "(choose a key)"),
    "desc": ("설명", "Note"),
    "desc_hint": ("예: 파일 빠르게 열기", "e.g. Open file quickly"),
    "desc_needed": ("설명을 적으면 저장할 수 있습니다.", "Type a note to save."),
    "save": ("저장", "Save"),
    "save_next": ("저장하고 계속 추가", "Save and add another"),
    "cancel": ("취소", "Cancel"),
    "close": ("닫기", "Close"),
    "exists": ("이미 있는 단축키입니다: {0}\n저장하면 바뀝니다.", "Already used: {0}\nSaving will replace it."),
    "to_profile": ("저장할 프로필: {0}", "Profile: {0}"),
    # 프로필 창
    "name": ("이름", "Name"),
    "apps": ("연결할 앱", "Linked apps"),
    "apps_hint": ("실행 파일 이름을 적습니다(예: EXCEL.EXE). 이 앱을 쓰면 프로필이 자동으로 바뀝니다. 여러 개는 쉼표로 나눕니다.",
                  "Enter program file names (e.g. EXCEL.EXE). The profile opens when you use them. "
                  "Separate them with commas."),
    "use_current": ("{0} 넣기", "Add {0}"),
    "detect": ("이 프로필에서 키 읽기", "Read keys while this profile is open"),
    "detect_hint": ("끄면 키를 전혀 읽지 않고 메모만 보여 줍니다. 안티치트가 있는 게임에서는 끄는 것을 권합니다.",
                    "When off, keys are not read at all and only the notes are shown. "
                    "Turn it off for games with anti-cheat."),
    "bad_name": ("프로필 이름으로 쓸 수 없습니다: {0}\n\\ / : * ? \" < > | 는 넣을 수 없습니다.",
                 "This name cannot be used: {0}\nDo not use \\ / : * ? \" < > |"),
    "name_needed": ("프로필 이름을 적어 주세요.", "Enter a profile name."),
    "profile_exists": ("'{0}' 프로필이 이미 있습니다.", "Profile '{0}' already exists."),
    "bad_profile": ("프로필 파일을 읽을 수 없습니다: {0}", "Could not read the profile: {0}"),
    "file_error": ("파일을 처리하지 못했습니다.\n{0}", "The file operation failed.\n{0}"),
    "autostart_error": ("Windows 시작 설정을 바꾸지 못했습니다.\n{0}", "Could not change the startup setting.\n{0}"),
    "replace_profile": ("'{0}' 프로필이 이미 있습니다. 지금 메모를 지우고 가져온 메모로 바꿀까요?",
                        "Profile '{0}' already exists. Replace its notes with the imported ones?"),
    "ask_delete": ("'{0}' 프로필을 휴지통으로 옮길까요?", "Move profile '{0}' to the recycle bin?"),
    # 설정
    "look": ("모양", "Look"),
    "layout_name": ("{0}키", "{0} keys"),
    "language": ("언어", "Language"),
    "theme": ("테마", "Theme"),
    "theme_system": ("Windows 설정 따르기", "Follow Windows"),
    "theme_light": ("밝게", "Light"),
    "theme_dark": ("어둡게", "Dark"),
    "text_size": ("글자 크기", "Text size"),
    "layout": ("키보드 배열", "Keyboard layout"),
    "colors": ("키 색", "Key colors"),
    "base_color": ("기본", "Base"),
    "press_color": ("누른 키", "Pressed"),
    "saved_color": ("메모가 있는 키", "Has a note"),
    "multi_color": ("이어 누를 키", "Next key"),
    "reset_colors": ("처음 색으로", "Reset colors"),
    "guide_group": ("안내 창", "Guide window"),
    "hotkey_overlay": ("안내 창 켜고 끄기", "Show or hide the guide"),
    "hotkey_add": ("지금 쓰는 앱에 메모 추가", "Add a note for the current app"),
    "hotkey_taken": ("다른 프로그램이 쓰고 있는 단축키입니다. 바꿔 주세요.",
                     "Another program uses this shortcut. Choose a different one."),
    "hotkey_same": ("'{0}'에서 이미 쓰는 단축키입니다. 다른 키를 눌러 주세요.",
                    "Already used for '{0}'. Choose a different one."),
    "hotkey_off": ("사용 안 함 (클릭해서 지정)", "Off (click to set)"),
    "hotkey_remove": ("해제", "Remove"),
    "hotkey_needs_mod": ("Ctrl, Alt, Shift, Win 중 하나와 함께 누르세요.", "Include Ctrl, Alt, Shift or Win."),
    "view": ("보기", "View"),
    "view_keyboard": ("키보드", "Keyboard"),
    "view_list": ("목록", "List"),
    "opacity": ("불투명도", "Opacity"),
    "click_through": ("마우스 클릭 통과시키기", "Let mouse clicks pass through"),
    "click_through_menu": ("마우스 클릭 통과시키기 (설정에서 해제)", "Let clicks pass through (turn off in Settings)"),
    "hold": ("Ctrl, Alt, Win을 길게 눌러 잠깐 보기", "Hold Ctrl, Alt or Win for a quick look"),
    "hold_off": ("끄기", "Off"),
    "seconds": ("{0}초", "{0} s"),
    "behavior": ("동작", "Behavior"),
    "auto_switch": ("쓰는 앱에 맞춰 프로필 바꾸기", "Switch profiles with the app in use"),
    "fallback": ("연결된 프로필이 없는 앱", "Apps without a profile"),
    "fallback_keep": ("그대로 두기", "Keep the current one"),
    "show_all": ("다른 앱에서 누른 글자도 모두 표시", "Also show plain letters typed in other apps"),
    "show_all_hint": ("켜면 비밀번호를 칠 때도 화면에 나옵니다.", "This also shows keys while you type passwords."),
    "close_to_tray": ("창을 닫아도 트레이에서 계속 실행", "Keep running in the tray when closed"),
    "autostart": ("Windows를 켤 때 함께 시작", "Start with Windows"),
    "privacy": ("누른 키는 저장하거나 인터넷으로 보내지 않습니다.", "Keys are never saved or sent anywhere."),
    # 트레이
    "open": ("창 열기", "Open"),
    "quit": ("종료", "Quit"),
    "tray_notice": ("트레이에서 계속 실행됩니다. {0}을 누르면 안내 창이 뜹니다. 끝내려면 트레이 아이콘을 오른쪽 클릭해 종료를 누르세요.",
                    "Still running in the tray. Press {0} to show the guide. To quit, right-click the tray icon."),
    "tray_notice_plain": ("트레이에서 계속 실행됩니다. 끝내려면 트레이 아이콘을 오른쪽 클릭해 종료를 누르세요.",
                          "Still running in the tray. To quit, right-click the tray icon."),
}


def system_language():
    code = ""
    if os.name == "nt":
        import ctypes
        return "ko" if ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF == 0x12 else "en"
    try:
        code = locale.getlocale()[0] or ""
    except ValueError:
        pass
    return "ko" if code.lower().startswith("ko") else "en"


def set_language(lang):
    global _lang
    _lang = lang if lang in ("ko", "en") else system_language()


def lang():
    return _lang


def tr(key, *args):
    text = TEXT[key][0 if _lang == "ko" else 1]
    return text.format(*args) if args else text
