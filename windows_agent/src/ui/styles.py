"""Modern Dark Glassmorphic Theme and Stylesheets for PySide6 UI."""

DARK_THEME_QSS = """
QMainWindow, QDialog, QWidget#MainContainer {
    background-color: #0f172a;
    color: #f8fafc;
    font-family: "Segoe UI", system-ui, -apple-system, sans-serif;
    font-size: 13px;
}

QFrame#HeaderFrame {
    background-color: #1e293b;
    border-bottom: 1px solid #334155;
    border-top-left-radius: 12px;
    border-top-right-radius: 12px;
}

QLabel#AppTitle {
    font-size: 15px;
    font-weight: bold;
    color: #f8fafc;
    letter-spacing: 0.5px;
}

QLabel#StatusBadge {
    font-size: 11px;
    font-weight: 600;
    padding: 3px 8px;
    border-radius: 10px;
    background-color: #334155;
    color: #94a3b8;
}

QLabel#StatusBadge[state="listening"] {
    background-color: #065f46;
    color: #34d399;
}

QLabel#StatusBadge[state="thinking"] {
    background-color: #3730a3;
    color: #a5b4fc;
}

QLabel#StatusBadge[state="executing"] {
    background-color: #854d0e;
    color: #fde047;
}

QLabel#StatusBadge[state="speaking"] {
    background-color: #164e63;
    color: #67e8f9;
}

QComboBox {
    background-color: #1e293b;
    border: 1px solid #334155;
    border-radius: 6px;
    color: #f8fafc;
    padding: 4px 10px;
    font-size: 12px;
}

QComboBox:hover {
    border-color: #6366f1;
}

QComboBox QAbstractItemView {
    background-color: #1e293b;
    border: 1px solid #334155;
    selection-background-color: #6366f1;
    color: #f8fafc;
}

QPushButton {
    background-color: #334155;
    color: #f8fafc;
    border: none;
    border-radius: 6px;
    padding: 6px 12px;
    font-weight: 500;
}

QPushButton:hover {
    background-color: #475569;
}

QPushButton:pressed {
    background-color: #1e293b;
}

QPushButton#EmergencyStopBtn {
    background-color: #dc2626;
    color: #ffffff;
    font-weight: bold;
    border-radius: 6px;
    padding: 5px 12px;
}

QPushButton#EmergencyStopBtn:hover {
    background-color: #ef4444;
}

QPushButton#SendBtn {
    background-color: #6366f1;
    color: #ffffff;
    font-weight: bold;
    border-radius: 6px;
}

QPushButton#SendBtn:hover {
    background-color: #4f46e5;
}

QPushButton#MicBtn {
    background-color: #1e293b;
    border: 1px solid #334155;
    border-radius: 20px;
    min-width: 40px;
    min-height: 40px;
    font-size: 16px;
}

QPushButton#MicBtn:hover {
    border-color: #10b981;
    background-color: #064e3b;
}

QPushButton#MicBtn[active="true"] {
    background-color: #10b981;
    color: #ffffff;
    border-color: #34d399;
}

QLineEdit, QTextEdit {
    background-color: #1e293b;
    border: 1px solid #334155;
    border-radius: 8px;
    color: #f8fafc;
    padding: 8px 12px;
    font-size: 13px;
}

QLineEdit:focus, QTextEdit:focus {
    border: 1px solid #6366f1;
}

QTextBrowser {
    background-color: #0b1120;
    border: 1px solid #1e293b;
    border-radius: 8px;
    color: #e2e8f0;
    padding: 10px;
}

QScrollBar:vertical {
    background: #0f172a;
    width: 6px;
    margin: 0;
}

QScrollBar::handle:vertical {
    background: #334155;
    border-radius: 3px;
}

QScrollBar::handle:vertical:hover {
    background: #6366f1;
}

QTabWidget::pane {
    border: 1px solid #334155;
    border-radius: 8px;
    background-color: #0b1120;
}

QTabBar::tab {
    background: #1e293b;
    color: #94a3b8;
    padding: 6px 14px;
    border-top-left-radius: 6px;
    border-top-right-radius: 6px;
    margin-right: 2px;
}

QTabBar::tab:selected {
    background: #334155;
    color: #f8fafc;
    font-weight: 600;
}
"""

