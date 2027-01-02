"""메인 창과 안내 창이 함께 쓰는 메모 목록."""
import html

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QListWidget, QListWidgetItem

from . import i18n, keys

COMBO = Qt.ItemDataRole.UserRole


def tooltip(text):
    """메모에 <b> 같은 글자가 있어도 서식으로 바뀌지 않게 한다."""
    return "<qt>" + html.escape(text).replace("\n", "<br>") + "</qt>" if text else ""


def fill_list(widget: QListWidget, controller, text=""):
    """누른 조합키와 검색어에 맞게 목록을 다시 채우고, 고르던 항목은 그대로 둔다."""
    if widget.currentItem():
        widget.chosen = (controller.profile, widget.currentItem().data(COMBO))
    profile, current = getattr(widget, "chosen", (None, None))
    held = keys.held_modifiers(controller.shortcuts, controller.active())
    widget.clear()
    for combo in keys.search(controller.shortcuts, text, held, i18n.lang()):
        info = controller.shortcuts[combo]
        star = "★ " if info.get("pin") else ""
        item = QListWidgetItem(f"{star}{keys.combo_text(combo, i18n.lang())}   {info.get('desc', '')}")
        item.setData(COMBO, combo)
        item.setToolTip(tooltip(info.get("desc", "")))
        widget.addItem(item)
        if combo == current and profile == controller.profile:
            widget.setCurrentItem(item)


def note_text(controller):
    """마지막으로 누른 단축키와 그 설명. 아직 없으면 빈 글자."""
    combo = controller.last_combo
    if not combo:
        return ""
    text = keys.combo_text(combo, i18n.lang())
    info = controller.shortcuts.get(combo)
    return f"{text}   {info.get('desc', '')}" if info else i18n.tr("no_note", text)


def status_text(controller):
    """키를 읽지 못하는 이유. 정상이면 빈 글자."""
    if controller.paused:
        return i18n.tr("status_paused")
    if not controller.data["metadata"]["detect_keys"]:
        return i18n.tr("status_profile_off", controller.profile or "")
    if controller.app_elevated:
        return i18n.tr("status_elevated", controller.app)
    return ""
