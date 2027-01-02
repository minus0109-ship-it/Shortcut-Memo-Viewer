"""화면 키보드. 키 위에 메모를 함께 적는다."""
from PyQt6.QtCore import QRectF, QSize, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QFontMetricsF, QPainter, QPen
from PyQt6.QtWidgets import QSizePolicy, QToolTip, QWidget

from . import i18n, keys, theme
from .store import load_layout
from .widgets import tooltip


ARROWS = {"left": "←", "right": "→", "up": "↑", "down": "↓"}
STRETCH = 1.45      # 세로로 남는 자리는 키를 이만큼까지 늘려 메모를 더 보여 준다.


class Key:
    def __init__(self, label, x, y, w, h):
        self.label = label.strip() or "Space"
        name = self.label.lower()
        self.id = {"한/영": "hangul", "한자": "hanja"}.get(name, name)
        self.label = ARROWS.get(name, self.label)
        self.side = self.id           # 왼쪽, 오른쪽을 구분한 이름
        self.unit = QRectF(x, y, w, h)
        self.rect = QRectF()


class KeyboardView(QWidget):
    key_clicked = pyqtSignal(str)

    def __init__(self, controller, compact=False, parent=None):
        super().__init__(parent)
        self.c = controller
        self.compact = compact
        self.keys = []
        self.layout_name = None
        self.hovered = None
        if not compact:
            self.setMouseTracking(True)
            self.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.reload()
        for signal in (controller.keys_changed, controller.profile_changed):
            signal.connect(self.update)
        controller.settings_changed.connect(self.reload)

    def reload(self):
        name = self.c.settings["layout"]
        if name != self.layout_name:
            try:
                items = load_layout(name)
            except (OSError, ValueError):
                self.c.report("bad_profile", f"{name}.json")
                items = load_layout("87key")
            self.layout_name = name
            self.keys = [Key(*item) for item in items]
            for modifier in keys.MODIFIERS:
                same = sorted((k for k in self.keys if k.id == modifier), key=lambda k: k.unit.x())
                if len(same) > 1:
                    same[0].side, same[-1].side = f"{modifier}_l", f"{modifier}_r"
            self.cols = max(k.unit.right() for k in self.keys)
            self.rows = max(k.unit.bottom() for k in self.keys)
            self.arrange()
            self.updateGeometry()
        self.update()

    def sizeHint(self):
        return QSize(round(self.cols * 58), round(self.rows * 74))

    def minimumSizeHint(self):
        return QSize(round(self.cols * 24), round(self.rows * 24))

    def heightForWidth(self, width):
        return round(width / self.cols * self.rows * 1.15)

    def resizeEvent(self, event):
        self.arrange()

    def arrange(self):
        unit = min(self.width() / self.cols, self.height() / self.rows)
        tall = min(self.height() / self.rows, unit * STRETCH)
        left = (self.width() - unit * self.cols) / 2
        top = (self.height() - tall * self.rows) / 2
        gap = max(1.0, unit * 0.035)
        for k in self.keys:
            r = k.unit
            k.rect = QRectF(left + r.x() * unit, top + r.y() * tall, r.width() * unit, r.height() * tall
                            ).adjusted(gap, gap, -gap, -gap)
        self.unit = unit

    def is_pressed(self, key):
        """한 쪽만 누르면 그 쪽만 표시한다. 배열에 한/영 키가 없으면 오른쪽 Alt로 본다."""
        pressed = set(self.c.pressed)
        ids = {k.id for k in self.keys}
        for name, side in (("hangul", "alt_r"), ("hanja", "ctrl_r")):
            if name in pressed and name not in ids:
                pressed.add(side)
        if key.side in pressed or key.id in pressed:
            return True
        if key.side == key.id and key.id in keys.MODIFIERS:
            return bool(pressed & {f"{key.id}_l", f"{key.id}_r"})
        return False

    def state(self):
        """그릴 내용: {키: 설명 또는 None}, 메모가 든 키 모음, 조합키를 누른 상태인지"""
        shortcuts = self.c.shortcuts
        used = {n for combo in shortcuts for n in keys.split_combo(combo)}
        active = self.c.active()
        return keys.guide(shortcuts, active), used, bool(keys.held_modifiers(shortcuts, active))

    def paintEvent(self, event):
        colors = theme.colors(self.c.settings)
        labels, used, active = self.state()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        scale = self.c.settings["text_size"] / 100
        name_font, memo_font = QFont(self.font()), QFont(self.font())
        # 글자가 키보다 커지지 않게 키 크기에 맞춰 상한을 둔다.
        name_px = min(max(9, self.unit * 0.24) * scale, self.unit * 0.42)
        memo_px = min(max(9, self.unit * 0.21) * scale, self.unit * 0.32)
        name_font.setPixelSize(max(6, round(name_px)))
        name_font.setBold(True)
        memo_font.setPixelSize(max(6, round(memo_px)))

        for k in self.keys:
            pressed = self.is_pressed(k)
            selected = k.id in self.c.virtual
            lit = k.id in labels
            if pressed:
                fill = colors["press_color"]
            elif lit:
                fill = colors["multi_color"] if active else colors["saved_color"]
            else:
                fill = colors["base_color"]
            text = theme.text_on(fill)
            # 색을 구분하기 어려워도 알 수 있게 테두리 굵기를 함께 바꾼다.
            strong = pressed or selected
            width = max(2.0, self.unit * 0.055) if strong else max(1.5, self.unit * 0.03) if lit else 1.0
            border = colors["text"] if strong or (lit and active) else colors["accent"] if lit else colors["control"]
            p.setPen(QPen(QColor(border), width))
            p.setBrush(QColor(fill))
            rect = k.rect.adjusted(width / 2, width / 2, -width / 2, -width / 2)
            radius = self.unit * 0.11
            p.drawRoundedRect(rect, radius, radius)
            if k is self.hovered:
                p.setPen(QPen(QColor(colors["accent"]), 2))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawRoundedRect(rect, radius, radius)

            p.setPen(QColor(text))
            pad = self.unit * 0.09
            inner = rect.adjusted(pad, pad * 0.6, -pad, -pad * 0.6)
            memo = labels.get(k.id)
            # 긴 키 이름은 자르지 않고 글자를 줄여 칸에 맞춘다.
            font = QFont(name_font)
            metrics = QFontMetricsF(font)
            while font.pixelSize() > 6 and metrics.horizontalAdvance(k.label) > inner.width():
                font.setPixelSize(font.pixelSize() - 1)
                metrics = QFontMetricsF(font)
            p.setFont(font)
            name = k.label
            if memo:
                p.drawText(inner, Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft, name)
                p.setFont(memo_font)
                area = QRectF(inner.x(), inner.y() + metrics.height(), inner.width(), inner.height() - metrics.height())
                self.draw_memo(p, area, memo, QFontMetricsF(memo_font))
            else:
                p.drawText(inner, Qt.AlignmentFlag.AlignCenter, name)
                if not active and k.id in used:
                    size = max(3.0, self.unit * 0.1)
                    p.setPen(Qt.PenStyle.NoPen)
                    p.setBrush(QColor(colors["accent"]))
                    p.drawEllipse(QRectF(rect.right() - size - pad * 0.6, rect.top() + pad * 0.6, size, size))
        p.end()

    @staticmethod
    def draw_memo(p, area, memo, metrics):
        """칸에 들어가는 줄 수만큼만 적고 나머지는 줄인다."""
        lines = max(1, int(area.height() / metrics.height() + 0.1))
        rest = " ".join(memo.split())
        y = area.y()
        for i in range(lines):
            if not rest:
                break
            if i == lines - 1:
                line, rest = metrics.elidedText(rest, Qt.TextElideMode.ElideRight, area.width()), ""
            else:
                n = len(rest)
                while n > 1 and metrics.horizontalAdvance(rest[:n]) > area.width():
                    n -= 1
                space = rest.rfind(" ", 0, n + 1)
                if n < len(rest) and space > 0:
                    n = space
                line, rest = rest[:n], rest[n:].strip()
            p.drawText(QRectF(area.x(), y, area.width() + 1, metrics.height()), Qt.AlignmentFlag.AlignLeft, line)
            y += metrics.height()

    def key_at(self, pos):
        return next((k for k in self.keys if k.rect.contains(pos)), None)

    def mouseMoveEvent(self, event):
        if self.compact:
            event.ignore()
            return
        key = self.key_at(event.position())
        if key is not self.hovered:
            self.hovered = key
            self.setCursor(Qt.CursorShape.PointingHandCursor if key else Qt.CursorShape.ArrowCursor)
            self.update()
            found = [c for c in keys.search(self.c.shortcuts, "") if key and key.id in keys.split_combo(c)]
            lines = [f"{keys.combo_text(c, i18n.lang())}  {self.c.shortcuts[c].get('desc', '')}" for c in found[:12]]
            QToolTip.showText(event.globalPosition().toPoint(), tooltip("\n".join(lines)), self)

    def leaveEvent(self, event):
        self.hovered = None
        self.update()

    def mousePressEvent(self, event):
        if self.compact:
            event.ignore()
            return
        key = self.key_at(event.position())
        if key:
            self.key_clicked.emit(key.id)
