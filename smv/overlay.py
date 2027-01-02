"""다른 프로그램 위에 떠 있는 안내 창. 클릭해도 쓰던 프로그램의 입력 초점을 가져가지 않는다."""
from PyQt6.QtCore import QPoint, QRectF, Qt, QTimer
from PyQt6.QtGui import QColor, QGuiApplication, QPainter, QPen
from PyQt6.QtWidgets import QHBoxLayout, QLabel, QListWidget, QMenu, QSizePolicy, QToolButton, QVBoxLayout, QWidget

from . import theme
from .i18n import tr
from .keyboard_view import KeyboardView
from .widgets import fill_list, note_text, status_text

EDGE = 18
LIST_MIN = (240, 160)


class Overlay(QWidget):
    def __init__(self, controller):
        super().__init__(None, self.flags(controller))
        self.c = controller
        self.click_through = controller.settings["overlay_click_through"]
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setWindowTitle(tr("guide"))
        self.sticky = False          # 단축키로 켠 상태. 길게 눌러 잠깐 본 것과 구분한다.
        self.drag = None
        self.resized = False

        box = QVBoxLayout(self)
        box.setContentsMargins(12, 8, 12, 12)
        box.setSpacing(6)
        top = QHBoxLayout()
        self.title = QLabel()
        self.title.setObjectName("muted")
        self.note = QLabel()
        self.note.setObjectName("section")
        self.note.setTextFormat(Qt.TextFormat.PlainText)
        self.note.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.close_button = QToolButton()
        self.close_button.setText("✕")
        self.close_button.setObjectName("small")
        self.close_button.setAccessibleName(tr("close"))
        self.close_button.clicked.connect(self.dismiss)
        for label in (self.title, self.note):
            label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        top.addWidget(self.title)
        top.addSpacing(8)
        top.addWidget(self.note, 1)
        top.addWidget(self.close_button)
        box.addLayout(top)
        self.keyboard = KeyboardView(controller, compact=True)
        box.addWidget(self.keyboard, 1)
        self.list = QListWidget()
        self.list.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.list.setSelectionMode(QListWidget.SelectionMode.NoSelection)
        self.list.setWordWrap(True)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        box.addWidget(self.list, 1)

        for signal in (controller.keys_changed, controller.profile_changed, controller.status_changed):
            signal.connect(self.refresh)
        controller.settings_changed.connect(self.apply_settings)
        controller.overlay_requested.connect(self.toggle)
        controller.hold_changed.connect(self.on_hold)
        self._save_timer = QTimer(self, singleShot=True, interval=400)
        self._save_timer.timeout.connect(self.save_place)
        self.apply_settings()

    @staticmethod
    def flags(controller):
        flags = (Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint
                 | Qt.WindowType.WindowDoesNotAcceptFocus)
        if controller.settings["overlay_click_through"]:
            flags |= Qt.WindowType.WindowTransparentForInput
        return flags

    def apply_settings(self):
        s = self.c.settings
        if s["overlay_click_through"] != self.click_through:
            self.click_through = s["overlay_click_through"]
            visible = self.isVisible()
            self.setWindowFlags(self.flags(self.c))
            if visible:
                self.show()
        self.close_button.setVisible(not self.click_through)
        self.setStyleSheet(theme.style_sheet(s))
        self.setWindowOpacity(max(40, min(100, s["overlay_opacity"])) / 100)
        as_list = s["overlay_view"] == "list"
        self.keyboard.setVisible(not as_list)
        self.list.setVisible(as_list)
        self.place(s["overlay_width"])
        self.refresh()

    # 크기와 위치
    def place(self, width):
        screen = self.screen_for(self.c.settings["overlay_pos"])
        area = screen.availableGeometry()
        as_list = self.c.settings["overlay_view"] == "list"
        if as_list:
            width, height = self.c.settings["overlay_list_size"] or (
                max(340, round(3.4 * theme.font_px(self.c.settings) * 8)), min(round(area.height() * 0.6), 620))
            width, height = max(LIST_MIN[0], min(width, area.width())), max(LIST_MIN[1], height)
        else:
            width = max(420, min(width, area.width()))
            header = self.layout().contentsMargins().top() + self.close_button.sizeHint().height() + 18
            height = self.keyboard.heightForWidth(width - 24) + header
        self.resize(width, min(height, area.height()))
        pos = self.c.settings["overlay_pos"]
        if pos:
            x = max(area.left(), min(pos[0], area.right() + 1 - self.width()))
            y = max(area.top(), min(pos[1], area.bottom() + 1 - self.height()))
        elif as_list:
            x, y = area.right() - self.width() - 24, area.top() + (area.height() - self.height()) // 2
        else:
            x, y = area.left() + (area.width() - self.width()) // 2, area.bottom() - self.height() - 24
        self.move(x, y)

    @staticmethod
    def screen_for(pos):
        """저장한 위치의 모니터. 모니터를 뺐으면 주 모니터를 쓴다."""
        return (pos and QGuiApplication.screenAt(QPoint(pos[0] + 40, pos[1] + 20))) or QGuiApplication.primaryScreen()

    def save_place(self):
        s = self.c.settings
        s["overlay_pos"] = [self.x(), self.y()]
        if s["overlay_view"] == "list":
            if self.resized:
                s["overlay_list_size"] = [self.width(), self.height()]
        else:
            s["overlay_width"] = self.width()
        self.c.save_settings()

    # 켜고 끄기
    def toggle(self):
        self.sticky = not self.sticky
        self.reveal(self.sticky)

    def dismiss(self):
        self.sticky = False
        self.hide()

    def on_hold(self, holding):
        if not self.sticky:
            self.reveal(holding)

    def reveal(self, visible):
        if visible and not self.isVisible():
            self.place(self.c.settings["overlay_width"])     # 그사이 모니터가 바뀌었을 수 있다.
        self.setVisible(visible)

    def showEvent(self, event):
        self.fill()
        super().showEvent(event)

    def refresh(self):
        # 보이지 않을 때는 채우지 않고, 보일 때 showEvent에서 채운다.
        if self.isVisible():
            self.fill()

    def fill(self):
        self.title.setText(self.c.profile or tr("no_profile"))
        self.note.setText(status_text(self.c) or note_text(self.c))
        if self.c.settings["overlay_view"] == "list":
            fill_list(self.list, self.c)

    def paintEvent(self, event):
        colors = theme.colors(self.c.settings)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(QPen(QColor(colors["control"]), 1))
        p.setBrush(QColor(colors["window"]))
        p.drawRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), 10, 10)
        # 오른쪽 아래를 끌면 크기가 바뀐다는 표시
        p.setPen(QPen(QColor(colors["muted"]), 1.5))
        r, b = self.width() - 5, self.height() - 5
        for d in (4, 8):
            p.drawLine(r - d, b, r, b - d)

    # 마우스로 옮기기와 크기 바꾸기
    def mousePressEvent(self, event):
        if event.button() != Qt.MouseButton.LeftButton:
            return
        pos = event.position().toPoint()
        resize = pos.x() > self.width() - EDGE and pos.y() > self.height() - EDGE
        self.drag = (resize, event.globalPosition().toPoint(), self.pos(), self.size())

    def mouseMoveEvent(self, event):
        if not self.drag:
            return
        resize, start, pos, size = self.drag
        delta = event.globalPosition().toPoint() - start
        if resize:
            if self.c.settings["overlay_view"] == "list":
                self.resized = True
                self.resize(max(LIST_MIN[0], size.width() + delta.x()), max(LIST_MIN[1], size.height() + delta.y()))
            else:
                width = max(420, size.width() + delta.x())
                header = self.height() - self.keyboard.heightForWidth(self.width() - 24)
                self.resize(width, self.keyboard.heightForWidth(width - 24) + header)
        else:
            self.move(pos + delta)
        self._save_timer.start()

    def mouseReleaseEvent(self, event):
        self.drag = None

    def contextMenuEvent(self, event):
        menu = QMenu(self)
        as_list = self.c.settings["overlay_view"] == "list"
        menu.addAction(tr("view_keyboard" if as_list else "view_list"),
                       lambda: self.c.set_setting("overlay_view", "keyboard" if as_list else "list"))
        menu.addAction(tr("click_through_menu"), lambda: self.c.set_setting("overlay_click_through", True))
        menu.addAction(tr("close"), self.dismiss)
        menu.exec(event.globalPos())
