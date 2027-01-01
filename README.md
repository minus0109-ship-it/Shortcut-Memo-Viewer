# Shortcut Memo Viewer (단축키 메모 뷰어)

[English](#english) | [한국어](#한국어)

![Ctrl과 P를 누른 화면](docs/screenshot.png)

---

## English

A desktop app that shows the keys you press on a virtual keyboard, along with the notes you wrote for them.

### Features

* **Live key display:** Pressed keys turn red. While you hold a key such as Ctrl, the keys you can combine with it turn yellow.
* **Notes on keys:** Right-click a key to add, edit or delete its description. For a combination such as Ctrl+Shift+P, right-click P and use **Add Key** once for each extra key.
* **Profiles:** Keep a separate profile for each program or game. Profiles are JSON files that you can import and export.
* **Settings:** Change the key colors and switch between English and Korean.

### Run

Requires Python 3.

```bash
git clone https://github.com/minus0109-ship-it/Shortcut-Memo-Viewer.git
cd Shortcut-Memo-Viewer
pip install -r requirements.txt
python main.py
```

On macOS, allow your terminal under Accessibility and Input Monitoring so the app can read key presses.

### Layouts and profiles

* `layouts/87key.json` is an 87-key layout. To use another keyboard, add a JSON file in the same format (rows of key names, with `w` for width and `x`, `y` for spacing).
* `profiles/VS Code.json` is a sample profile. Its descriptions are in Korean.

### Tests

```bash
pip install pytest
python -m pytest
```

---

## 한국어

누른 키를 화면 속 키보드에 표시하고, 직접 적어 둔 설명을 보여 주는 데스크톱 앱입니다.

### 기능

* **실시간 표시:** 누른 키가 빨간색으로 바뀝니다. Ctrl 같은 키를 누르고 있으면 함께 쓸 수 있는 키가 노란색으로 표시됩니다.
* **키마다 메모:** 키를 우클릭해서 설명을 추가하거나 고치고 지울 수 있습니다. Ctrl+Shift+P 같은 조합은 P를 우클릭한 뒤 **키 추가**로 나머지 키를 하나씩 넣습니다.
* **프로필:** 프로그램이나 게임마다 따로 저장합니다. JSON 파일이라 내보내거나 불러올 수 있습니다.
* **설정:** 키 색을 바꾸고 한국어와 영어 중에 고를 수 있습니다.

### 실행

Python 3이 필요합니다.

```bash
git clone https://github.com/minus0109-ship-it/Shortcut-Memo-Viewer.git
cd Shortcut-Memo-Viewer
pip install -r requirements.txt
python main.py
```

처음에는 영어로 켜집니다. Settings에서 한국어로 바꿀 수 있습니다.
macOS에서는 터미널에 손쉬운 사용과 입력 모니터링 권한을 줘야 키 입력을 읽을 수 있습니다.

### 배열과 프로필

* `layouts/87key.json`은 87키 배열입니다. 다른 키보드를 쓰려면 같은 형식으로 JSON 파일을 추가하세요. 줄마다 키 이름을 적고, `w`는 너비, `x`와 `y`는 간격입니다.
* `profiles/VS Code.json`은 예시 프로필입니다.

### 테스트

```bash
pip install pytest
python -m pytest
```

---

## License

[MIT](LICENSE)
