"""Hojas de estilo para controles de Qt (campos de texto, listas, desplegables)."""
CAMPO = """
QLineEdit, QComboBox, QDateTimeEdit {
    background: rgba(255,255,255,18); color: white; border: 1px solid rgba(255,255,255,22);
    border-radius: 9px; padding: 0 10px; selection-background-color: rgba(255,255,255,70);
}
QComboBox { padding-right: 28px; }
QLineEdit:focus, QComboBox:focus, QDateTimeEdit:focus { border: 1px solid rgba(255,255,255,70); }
QComboBox::drop-down, QDateTimeEdit::drop-down { border: none; width: 18px; }
QComboBox::down-arrow { image: none; width: 0; }
QComboBox QAbstractItemView {
    background: rgb(28,28,30); color: white; border: 1px solid rgba(255,255,255,30);
    selection-background-color: rgba(255,255,255,40); outline: none; padding: 4px;
}
QDateTimeEdit::up-button, QDateTimeEdit::down-button { width: 0; border: none; }
QCalendarWidget QWidget { background: rgb(28,28,30); color: white; }
QCalendarWidget QToolButton { color: white; background: transparent; }
QCalendarWidget QAbstractItemView:enabled { color: white; selection-background-color: rgba(255,255,255,60); }
"""

DESPLAZABLE = """
QScrollArea, QScrollArea > QWidget > QWidget { background: transparent; border: none; }
QScrollBar:vertical { background: transparent; width: 6px; margin: 2px; }
QScrollBar::handle:vertical { background: rgba(255,255,255,50); border-radius: 3px; min-height: 24px; }
QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page { height: 0; background: none; }
"""
