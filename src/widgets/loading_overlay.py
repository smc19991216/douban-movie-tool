"""加载动画：旋转指示器 + 提示文字。"""

from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QLabel, QProgressBar, QVBoxLayout, QWidget


class LoadingOverlay(QWidget):
    """居中的加载提示（不确定进度条 + 文案）。"""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.setSpacing(14)

        self.progress = QProgressBar()
        self.progress.setRange(0, 0)  # 不确定进度 → 动画滚动
        self.progress.setTextVisible(False)
        self.progress.setFixedWidth(220)
        self.progress.setFixedHeight(6)
        self.progress.setObjectName("LoadingBar")

        self.hint = QLabel("正在加载，请稍候…")
        self.hint.setObjectName("LoadingHint")
        self.hint.setAlignment(Qt.AlignmentFlag.AlignCenter)

        layout.addWidget(self.progress, alignment=Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.hint, alignment=Qt.AlignmentFlag.AlignCenter)

    def set_hint(self, text: str) -> None:
        """更新提示文字。"""
        self.hint.setText(text)