# pyinstaller build.spec  ->  dist/ShortcutMemoViewer/
# 실행할 때마다 임시 폴더에 푸는 단일 파일보다 빨리 켜지고 백신과 덜 부딪히는 폴더형으로 만든다.
a = Analysis(
    ["main.py"],
    datas=[("profiles", "profiles"), ("layouts", "layouts"), ("assets", "assets")],
    excludes=["tkinter", "PyQt6.QtQml", "PyQt6.QtQuick", "PyQt6.QtPdf", "PyQt6.QtDBus"],
)
DROP = ("opengl32sw.dll", "Qt6Pdf.dll", "Qt6Quick.dll", "Qt6Qml", "qpdf.dll")
a.binaries = [b for b in a.binaries if not b[0].replace("\\", "/").split("/")[-1].startswith(DROP)]
a.datas = [d for d in a.datas if "translations" not in d[0] or d[0].endswith("qtbase_ko.qm")]
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, exclude_binaries=True, name="ShortcutMemoViewer", console=False, icon="assets/icon.ico")
COLLECT(exe, a.binaries, a.datas, name="ShortcutMemoViewer")
