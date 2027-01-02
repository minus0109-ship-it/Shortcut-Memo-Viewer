"""색과 글자 크기."""
from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QGuiApplication, QIcon, QPainter, QPalette, QPen, QPixmap

from .store import RESOURCE_DIR

LIGHT = {
    "window": "#f4f5f7", "panel": "#ffffff", "text": "#1c2430", "muted": "#5a6575", "line": "#c9d0d9",
    "control": "#7f8b9a", "accent": "#1f5fbf", "accent_text": "#ffffff", "hover": "#e6ebf2",
    "base_color": "#ffffff", "press_color": "#c0392b", "saved_color": "#d6e6fb", "multi_color": "#ffe2a3",
}
DARK = {
    "window": "#1b1f26", "panel": "#252b34", "text": "#eef1f5", "muted": "#aeb8c5", "line": "#414b59",
    "control": "#8793a3", "accent": "#8ab8ff", "accent_text": "#0f1a2b", "hover": "#323a46",
    "base_color": "#2b323d", "press_color": "#ff8a7a", "saved_color": "#2f4a70", "multi_color": "#6b5217",
}
COLOR_KEYS = ("base_color", "press_color", "saved_color", "multi_color")


def is_dark(settings):
    if settings["theme"] == "system":
        return QGuiApplication.styleHints().colorScheme() == Qt.ColorScheme.Dark
    return settings["theme"] == "dark"


def colors(settings):
    result = dict(DARK if is_dark(settings) else LIGHT)
    for key in COLOR_KEYS:
        if settings[key] and QColor(settings[key]).isValid():
            result[key] = settings[key]
    return result


def luminance(color):
    def channel(v):
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4

    c = QColor(color)
    return 0.2126 * channel(c.redF()) + 0.7152 * channel(c.greenF()) + 0.0722 * channel(c.blueF())


def contrast(a, b):
    high, low = sorted((luminance(a), luminance(b)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def text_on(background):
    """배경색 위에서 더 잘 읽히는 글자색. 사용자가 고른 색에도 맞춘다."""
    return max(("#111820", "#ffffff"), key=lambda c: contrast(c, background))


def font_px(settings, base=14):
    return max(9, round(base * settings["text_size"] / 100))


def palette(settings):
    """스타일시트가 닿지 않는 곳(입력 안내 글자, 메시지 창 등)의 색"""
    c = colors(settings)
    result = QPalette()
    role = QPalette.ColorRole
    for key, roles in (("window", (role.Window,)), ("panel", (role.Base, role.Button, role.ToolTipBase)),
                       ("hover", (role.AlternateBase,)), ("muted", (role.PlaceholderText,)),
                       ("text", (role.WindowText, role.Text, role.ButtonText, role.ToolTipText)),
                       ("accent", (role.Highlight, role.Link)), ("accent_text", (role.HighlightedText,))):
        for r in roles:
            result.setColor(r, QColor(c[key]))
    return result


def style_sheet(settings):
    c = colors(settings)
    kind = "dark" if is_dark(settings) else "light"
    assets = (RESOURCE_DIR / "assets").as_posix()
    px = font_px(settings)
    return f"""
    * {{ font-family: "Segoe UI", "Malgun Gothic", "Apple SD Gothic Neo", sans-serif; font-size: {px}px; }}
    QWidget {{ color: {c['text']}; }}
    QMainWindow, QDialog, QMenu, QScrollArea, #page {{ background: {c['window']}; }}
    QLabel, QCheckBox {{ background: transparent; }}
    QLabel#muted {{ color: {c['muted']}; }}
    QLabel#title {{ font-size: {font_px(settings, 20)}px; font-weight: 600; }}
    QLabel#section {{ font-weight: 600; }}
    QLabel#warn {{ color: {'#ffb4a8' if is_dark(settings) else '#a3261a'}; }}
    QPushButton, QToolButton, QComboBox, QLineEdit {{
        background: {c['panel']}; border: 1px solid {c['control']}; border-radius: 6px;
        padding: 6px 12px; min-height: {max(20, px + 4)}px; }}
    QLineEdit {{ padding: 6px 10px; selection-background-color: {c['accent']};
        selection-color: {c['accent_text']}; placeholder-text-color: {c['muted']}; }}
    QPushButton:hover, QToolButton:hover {{ background: {c['hover']}; }}
    QPushButton:focus, QToolButton:focus, QComboBox:focus, QLineEdit:focus, QListWidget:focus {{
        border: 2px solid {c['accent']}; padding: 5px 11px; }}
    QListWidget:focus {{ padding: 3px; }}
    QPushButton:checked, QToolButton:checked, QPushButton#primary {{
        background: {c['accent']}; color: {c['accent_text']}; border-color: {c['accent']}; }}
    QPushButton#primary:focus, QPushButton:checked:focus, QToolButton:checked:focus {{ border: 2px solid {c['text']}; }}
    QPushButton:disabled, QToolButton:disabled {{ color: {c['muted']}; border-color: {c['line']}; }}
    QPushButton#primary:disabled {{ background: {c['panel']}; color: {c['muted']}; border-color: {c['line']}; }}
    QToolButton::menu-indicator, QPushButton::menu-indicator {{ image: none; }}
    QToolButton#small {{ padding: 2px; min-height: 18px; min-width: 24px; border-color: {c['line']}; }}
    QComboBox::drop-down {{ border: none; width: 28px; }}
    QComboBox::down-arrow {{ image: url("{assets}/arrow_{kind}.svg"); width: 16px; height: 16px; }}
    QCheckBox {{ spacing: 9px; padding: 3px; }}
    QCheckBox::indicator {{ width: {px + 3}px; height: {px + 3}px; border: 1px solid {c['control']};
        border-radius: 4px; background: {c['panel']}; }}
    QCheckBox::indicator:checked {{ background: {c['accent']}; border-color: {c['accent']};
        image: url("{assets}/check_{kind}.svg"); }}
    QCheckBox:focus {{ border: 1px solid {c['accent']}; border-radius: 4px; padding: 2px; }}
    QScrollBar:vertical {{ background: transparent; width: 12px; margin: 0; }}
    QScrollBar::handle:vertical {{ background: {c['control']}; border-radius: 4px; min-height: 30px; margin: 2px; }}
    QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page {{
        background: none; height: 0; }}
    QSlider::groove:horizontal {{ height: 4px; background: {c['control']}; border-radius: 2px; }}
    QSlider::handle:horizontal {{ width: 18px; margin: -8px 0; border-radius: 9px; background: {c['accent']}; }}
    QSlider::handle:horizontal:focus {{ border: 2px solid {c['text']}; }}
    QComboBox QAbstractItemView {{ background: {c['panel']}; selection-background-color: {c['accent']};
        selection-color: {c['accent_text']}; }}
    QListWidget {{ background: {c['panel']}; border: 1px solid {c['line']}; border-radius: 8px; padding: 4px; outline: 0; }}
    QListWidget::item {{ border-radius: 5px; padding: 6px; }}
    QListWidget::item:selected {{ background: {c['accent']}; color: {c['accent_text']}; }}
    QListWidget::item:hover:!selected {{ background: {c['hover']}; }}
    QFrame#card {{ background: {c['panel']}; border: 1px solid {c['line']}; border-radius: 8px; }}
    QMenu {{ border: 1px solid {c['line']}; padding: 4px; }}
    QMenu::item {{ padding: 6px 22px; border-radius: 4px; }}
    QMenu::item:selected {{ background: {c['accent']}; color: {c['accent_text']}; }}
    QMenu::separator {{ height: 1px; background: {c['line']}; margin: 4px 8px; }}
    QToolTip {{ background: {c['panel']}; color: {c['text']}; border: 1px solid {c['control']}; padding: 4px; }}
    """


def app_icon(paused=False):
    icon = QIcon()
    for size in (16, 24, 32, 48, 64, 128, 256):
        pixmap = QPixmap(size, size)
        pixmap.fill(Qt.GlobalColor.transparent)
        p = QPainter(pixmap)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        u = size / 16
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#77808c" if paused else "#1f5fbf"))
        p.drawRoundedRect(QRectF(0.5 * u, 0.5 * u, 15 * u, 15 * u), 3.5 * u, 3.5 * u)
        if paused:
            p.setBrush(QColor("#ffffff"))
            p.drawRect(QRectF(4.5 * u, 4 * u, 2.5 * u, 8 * u))
            p.drawRect(QRectF(9 * u, 4 * u, 2.5 * u, 8 * u))
        else:
            p.setBrush(QColor("#ffffff"))
            p.drawRoundedRect(QRectF(3 * u, 2.5 * u, 10 * u, 9.5 * u), 2 * u, 2 * u)
            p.setPen(QPen(QColor("#1f5fbf"), 1.4 * u, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawLine(QPointF(5.3 * u, 5.6 * u), QPointF(10.7 * u, 5.6 * u))
            p.drawLine(QPointF(5.3 * u, 8.7 * u), QPointF(8.6 * u, 8.7 * u))
        p.end()
        icon.addPixmap(pixmap)
    return icon
