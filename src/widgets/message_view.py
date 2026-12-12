"""通用提示控件：错误 / 空数据占位。"""

from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QLabel, QVBoxLayout, QWidget


class MessageView(QWidget):
    """居中展示图标 + 标题 + 描述的提示页。"""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._layout = QVBoxLayout(self)
        self._layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._layout.setSpacing(10)

        self.icon = QLabel("")
        self.icon.setObjectName("MessageIcon")
        self.icon.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.title = QLabel("")
        self.title.setObjectName("MessageTitle")
        self.title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.title.setWordWrap(True)

        self.detail = QLabel("")
        self.detail.setObjectName("MessageDetail")
        self.detail.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.detail.setWordWrap(True)
        self.detail.setMaximumWidth(520)

        self._layout.addWidget(self.icon, alignment=Qt.AlignmentFlag.AlignCenter)
        self._layout.addWidget(self.title, alignment=Qt.AlignmentFlag.AlignCenter)
        self._layout.addWidget(self.detail, alignment=Qt.AlignmentFlag.AlignCenter)

    def show_message(self, icon: str, title: str, detail: str = "") -> None:
        """显示一条提示。"""
        self.icon.setText(icon)
        self.title.setText(title)
        self.detail.setText(detail)
        self.detail.setVisible(bool(detail))