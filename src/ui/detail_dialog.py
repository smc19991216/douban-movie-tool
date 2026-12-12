"""电影详情弹窗：海报、片名、评分、剧情简介。"""

from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QPixmap
from PyQt6.QtWidgets import (
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from config import (
    TEXT_LOADING_SUMMARY,
    TEXT_NO_POSTER,
    TEXT_NO_RATING,
    TEXT_NO_SUMMARY,
)
from models import Movie

POSTER_WIDTH = 200
POSTER_HEIGHT = 280


class MovieDetailDialog(QDialog):
    """电影详情弹窗（深色主题、可滚动简介）。"""

    def __init__(self, movie: Movie, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._movie = movie
        self.setWindowTitle(movie.title or "电影详情")
        self.setObjectName("DetailDialog")
        self.setMinimumSize(640, 460)
        self.setModal(True)
        self._build_ui()

    # ------------------------------------------------------------------
    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 24, 24, 24)
        root.setSpacing(16)

        # 头部：海报 + 基本信息
        header = QHBoxLayout()
        header.setSpacing(20)

        self.poster_label = QLabel(TEXT_NO_POSTER)
        self.poster_label.setObjectName("DetailPoster")
        self.poster_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.poster_label.setFixedSize(POSTER_WIDTH, POSTER_HEIGHT)
        self.poster_label.setWordWrap(True)
        header.addWidget(self.poster_label, alignment=Qt.AlignmentFlag.AlignTop)

        info_box = QVBoxLayout()
        info_box.setSpacing(10)

        title = QLabel(self._movie.title or "未知影片")
        title.setObjectName("DetailTitle")
        title.setWordWrap(True)

        rating_text = (
            f"★ {self._movie.rating}" if self._movie.rating else TEXT_NO_RATING
        )
        rating = QLabel(rating_text)
        rating.setObjectName(
            "DetailRating" if self._movie.rating else "DetailRatingEmpty"
        )

        info_box.addWidget(title)
        info_box.addWidget(rating)

        meta = self._movie.info_line()
        if meta:
            meta_label = QLabel(meta)
            meta_label.setObjectName("DetailMeta")
            meta_label.setWordWrap(True)
            info_box.addWidget(meta_label)

        info_box.addStretch(1)
        header.addLayout(info_box, stretch=1)
        root.addLayout(header)

        # 分隔线
        line = QFrame()
        line.setFrameShape(QFrame.Shape.HLine)
        line.setObjectName("DetailDivider")
        root.addWidget(line)

        # 简介标题
        summary_title = QLabel("剧情简介")
        summary_title.setObjectName("DetailSection")
        root.addWidget(summary_title)

        # 简介（可滚动）
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setObjectName("DetailScroll")
        container = QWidget()
        container_layout = QVBoxLayout(container)
        container_layout.setContentsMargins(4, 4, 12, 4)
        container_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        summary = QLabel(self._movie.summary or TEXT_LOADING_SUMMARY)
        summary.setObjectName("DetailSummary")
        summary.setWordWrap(True)
        summary.setAlignment(
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop
        )
        container_layout.addWidget(summary)
        scroll.setWidget(container)
        root.addWidget(scroll, stretch=1)
        self._summary_label = summary
        self._summary_scroll = scroll

    # ------------------------------------------------------------------
    # 剧情简介状态
    # ------------------------------------------------------------------
    def set_summary_loading(self) -> None:
        """显示简介加载中状态。"""
        self._summary_label.setObjectName("DetailSummaryLoading")
        self._summary_label.setText(TEXT_LOADING_SUMMARY)
        self._repolish()

    def set_summary(self, summary: str) -> None:
        """展示解析到的剧情简介。"""
        if not summary:
            self.set_summary_unavailable()
            return
        self._summary_label.setObjectName("DetailSummary")
        self._summary_label.setText(summary)
        self._repolish()

    def set_summary_unavailable(self) -> None:
        """详情页解析失败：显示「暂无剧情简介」。"""
        self._summary_label.setObjectName("DetailSummary")
        self._summary_label.setText(TEXT_NO_SUMMARY)
        self._repolish()

    def scroll_summary_to_top(self) -> None:
        """简介滚动区域回到顶部。"""
        self._summary_scroll.verticalScrollBar().setValue(0)

    def _repolish(self) -> None:
        """对象名变化后重新应用样式。"""
        self._summary_label.style().unpolish(self._summary_label)
        self._summary_label.style().polish(self._summary_label)

    # ------------------------------------------------------------------
    def set_poster(self, pixmap: QPixmap) -> None:
        """设置海报图片。"""
        scaled = pixmap.scaled(
            self.poster_label.size(),
            Qt.AspectRatioMode.KeepAspectRatioByExpanding,
            Qt.TransformationMode.SmoothTransformation,
        )
        x = max(0, (scaled.width() - self.poster_label.width()) // 2)
        y = max(0, (scaled.height() - self.poster_label.height()) // 2)
        cropped = scaled.copy(
            x, y, self.poster_label.width(), self.poster_label.height()
        )
        self.poster_label.setText("")
        self.poster_label.setPixmap(cropped)