# Shortcut Memo Viewer (단축키 메모 뷰어)

[한국어](#한국어) | [English](#english)

![Ctrl을 누르면 이어 누를 키와 메모가 보이는 화면](docs/screenshot.png)

---

## 한국어

자꾸 잊는 단축키를 직접 적어 두고, 필요할 때 키보드 그림 위에서 바로 보는 Windows 프로그램입니다.

### 할 수 있는 것

* **키 위에 메모:** Ctrl을 누르면 이어 누를 수 있는 키마다 설명이 나옵니다. 화면의 Ctrl, Shift를 클릭해도 됩니다.
* **안내 창:** `Ctrl+Shift+F1`을 누르면 쓰던 프로그램 위에 안내 창이 뜹니다. 입력하던 곳은 그대로 유지됩니다. 끌어서 옮기고, 오른쪽 아래를 끌어 크기를 바꾸고, 오른쪽 클릭으로 목록 보기로 바꿀 수 있습니다.
* **앱에 맞춰 자동 전환:** 엑셀을 쓰면 엑셀 메모가, 브라우저를 쓰면 브라우저 메모가 열립니다.
* **눌러서 등록:** `Ctrl+N`을 누르고 단축키를 그대로 누른 다음 설명을 적고 Enter를 치면 저장됩니다. 쓰던 프로그램에서 `Ctrl+Shift+F2`를 눌러도 등록 창이 뜨고, 그 프로그램의 프로필이 없으면 거기서 바로 만들 수 있습니다.
* **찾기와 고정:** `Ctrl+F`로 단축키나 설명을 찾고, 자주 쓰는 것은 오른쪽 클릭으로 위에 고정합니다.
* **바로 저장, 되돌리기:** 고치면 바로 저장되고 `Ctrl+Z`로 되돌립니다.
* **예시 프로필:** Windows, 웹 브라우저, Excel, PowerPoint, VS Code가 들어 있습니다.

![다른 프로그램 위에 뜨는 안내 창](docs/guide.png)

### 누른 키는 어떻게 다루나

* 누른 키를 저장하거나 인터넷으로 보내지 않습니다.
* 다른 프로그램에서 치는 글자는 메모가 있는 키이거나 Ctrl, Alt, Win과 함께 누를 때만 표시합니다. 글자가 아닌 한/영과 한자 키는 항상 표시합니다. 비밀번호 칸을 알아내는 기능은 없으므로, 화면을 공유할 때는 **일시 정지**를 누르세요.

### 게임에서 쓸 때

* 메뉴의 **관리 > 새 프로필**에서 게임을 연결하고 조작법을 적습니다. `E` 같은 키 하나나 마우스 버튼도 적을 수 있습니다. 마우스 버튼은 목록에만 나오고 눌러도 표시되지 않습니다.
* 전용 전체 화면에서는 안내 창이 게임에 가려질 수 있습니다. 테두리 없는 창 모드로 바꾸거나 안내 창을 보조 모니터로 옮기세요.
* 게임에 코드를 넣거나 메모리를 읽지 않습니다. 그래도 모든 안티치트와 문제가 없다고 확인한 것은 아닙니다. 걱정되면 프로필에서 **이 프로필에서 키 읽기**를 끄세요. 키를 읽지 않고 메모만 보여 줍니다.

### 실행

[Releases](https://github.com/minus0109-ship-it/Shortcut-Memo-Viewer/releases)에서 `ShortcutMemoViewer.zip`을 받아 압축을 풀고 `ShortcutMemoViewer.exe`를 실행합니다. 서명이 없는 프로그램이라 Windows가 경고할 수 있습니다. 믿고 실행하려면 "추가 정보"를 누른 뒤 "실행"을 고르세요.

소스로 실행하려면 Python 3.10 이상이 필요합니다.

```bash
git clone https://github.com/minus0109-ship-it/Shortcut-Memo-Viewer.git
cd Shortcut-Memo-Viewer
pip install -r requirements.txt
python main.py
```

### 알아 둘 점

* 관리자 권한으로 실행한 창에서는 키를 읽지 못합니다. 그럴 때는 화면 아래에 알려 줍니다.
* 메모는 `%LOCALAPPDATA%\ShortcutMemoViewer`에 저장됩니다. **관리 > 메모 폴더 열기**로 볼 수 있습니다.
* 예전 버전에서 만든 프로필은 창에 끌어다 놓으면 들어옵니다.
* 다른 키보드 배열을 쓰려면 `layouts/87key.json`과 같은 형식으로 만들어 `%LOCALAPPDATA%\ShortcutMemoViewer\layouts` 폴더에 넣습니다. 폴더가 없으면 만드세요.
* Windows가 아닌 곳에서는 전역 단축키와 앱 자동 전환이 되지 않습니다. 시험해 보지 않았습니다.

### 개발

```bash
pip install pytest pyinstaller
python -m pytest
pyinstaller build.spec
```

---

## English

A Windows app for the shortcuts you keep forgetting. Write your own notes and see them on a picture of the keyboard when you need them. The sample notes are in Korean.

### Features

* **Notes on the keys:** Hold Ctrl and every key you can press next shows its note. You can also click Ctrl or Shift on the screen.
* **Guide window:** `Ctrl+Shift+F1` shows the guide over the program you are using without taking the keyboard focus. Drag it to move, drag the lower right corner to resize, right-click for the list view.
* **Follows your apps:** The profile changes with the program in use.
* **Press to add:** `Ctrl+N`, press the shortcut, type a note, press Enter. `Ctrl+Shift+F2` opens the same window from any program.
* **Search and pin:** `Ctrl+F` searches keys and notes. Right-click a note to pin it.
* **Saved at once:** Changes are saved immediately and `Ctrl+Z` takes them back.

### Privacy and games

* Keys are never saved or sent anywhere.
* Letters typed in other programs appear only if the key has a note or is pressed with Ctrl, Alt or Win. The Hangul and Hanja keys type no letters, so they always appear. Password fields are not detected, so use **Pause** when you share your screen.
* The guide can be hidden behind a game in exclusive fullscreen. Use borderless mode or a second monitor.
* The app does not inject code or read game memory, but it has not been tested with every anti-cheat. Turn off **Read keys while this profile is open** to show notes without reading any keys.

### Run

Download `ShortcutMemoViewer.zip` from [Releases](https://github.com/minus0109-ship-it/Shortcut-Memo-Viewer/releases), unzip it and run `ShortcutMemoViewer.exe`. The program is not signed, so Windows may show a warning first. To run from source you need Python 3.10 or later.

```bash
git clone https://github.com/minus0109-ship-it/Shortcut-Memo-Viewer.git
cd Shortcut-Memo-Viewer
pip install -r requirements.txt
python main.py
```

Keys cannot be read in windows that run as administrator. Notes are stored in `%LOCALAPPDATA%\ShortcutMemoViewer`. Drop profiles from an older version onto the window to import them. Global shortcuts and app switching work only on Windows; other systems are untested.

---

## License

[MIT](LICENSE)

실행 파일에는 PyQt6(GPL v3), pynput(LGPL v3) 등이 들어 있습니다. 각 라이선스는 zip의 `licenses` 폴더에 있습니다. / The release build bundles PyQt6 (GPL v3), pynput (LGPL v3) and others; see the `licenses` folder in the zip.
