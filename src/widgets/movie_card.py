"""电影卡片控件：海报 + 片名 + 评分。"""

from __future__ import annotations

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QPixmap
from PyQt6.QtWidgets import QFrame, QLabel, QVBoxLayout, QWidget

from config import TEXT_LOADING_POSTER, TEXT_NO_POSTER, TEXT_NO_RATING
from models import Movie

# 海报展示区域尺寸
POSTER_WIDTH = 168
POSTER_HEIGHT = 236


class MovieCard(QFrame):
    """单张电影卡片。

    Signals:
        clicked (Movie): 用户点击卡片。
    """

    clicked = pyqtSignal(object)

    def __init__(self, movie: Movie, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._movie = movie
        self._has_poster = False
        self._build_ui()
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    @property
    def movie(self) -> Movie:
        """卡片对应的电影数据。"""
        return self._movie

    # ------------------------------------------------------------------
    def _build_ui(self) -> None:
        self.setObjectName("MovieCard")
        self.setFixedWidth(POSTER_WIDTH + 24)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 14)
        layout.setSpacing(8)

        # 海报：有地址时先显示「加载中」，下载失败再回退「暂无海报」
        self.poster_label = QLabel(
            TEXT_LOADING_POSTER if self._movie.poster else TEXT_NO_POSTER
        )
        self.poster_label.setObjectName("CardPoster")
        self.poster_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.poster_label.setFixedSize(POSTER_WIDTH, POSTER_HEIGHT)
        self.poster_label.setWordWrap(True)
        layout.addWidget(self.poster_label)

        # 片名
        self.title_label = QLabel(self._movie.title or "未知影片")
        self.title_label.setObjectName("CardTitle")
        self.title_label.setWordWrap(True)
        self.title_label.setToolTip(self._movie.title)
        self.title_label.setFixedHeight(40)
        self.title_label.setAlignment(
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop
        )
        layout.addWidget(self.title_label)

        # 评分
        rating_text = (
            f"★ {self._movie.rating}" if self._movie.rating else TEXT_NO_RATING
        )
        self.rating_label = QLabel(rating_text)
        self.rating_label.setObjectName(
            "CardRating" if self._movie.rating else "CardRatingEmpty"
        )
        layout.addWidget(self.rating_label)

    # ------------------------------------------------------------------
    def set_poster_loading(self) -> None:
        """显示海报加载中状态（已有图片时不覆盖）。"""
        if self._has_poster:
            return
        self.poster_label.setText(TEXT_LOADING_POSTER)

    def set_poster_failed(self) -> None:
        """海报加载失败：回退到「暂无海报」占位。"""
        if self._has_poster:
            return
        self.poster_label.clear()
        self.poster_label.setText(TEXT_NO_POSTER)

    def set_poster(self, pixmap: QPixmap) -> None:
        """设置海报图片（等比裁剪填充展示区）。"""
        scaled = pixmap.scaled(
            self.poster_label.size(),
            Qt.AspectRatioMode.KeepAspectRatioByExpanding,
            Qt.TransformationMode.SmoothTransformation,
        )
        # 居中裁剪
        x = max(0, (scaled.width() - self.poster_label.width()) // 2)
        y = max(0, (scaled.height() - self.poster_label.height()) // 2)
        cropped = scaled.copy(
            x, y, self.poster_label.width(), self.poster_label.height()
        )
        self.poster_label.setText("")
        self.poster_label.setPixmap(cropped)
        self._has_poster = True

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802 - Qt 命名
        """左键释放时发出点击信号。"""
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self._movie)
        super().mouseReleaseEvent(event)