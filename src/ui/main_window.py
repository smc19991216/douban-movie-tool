"""主窗口与电影卡片 UI。

只负责展示与交互；网络请求一律交给 thread 层，通过信号刷新界面。
"""

from __future__ import annotations

from typing import Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPixmap
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from config import CARD_COLUMNS, PLACEHOLDER_SCORE, PLACEHOLDER_SUMMARY, USE_DEMO_DATA
from models import Movie
from service.movie_service import MovieService
from thread.movie_thread import HotMoviesThread, MovieDetailThread, PosterLoadThread


def _classify_error(message: str) -> tuple[str, str]:
    """将错误归类为弹窗标题 + 正文。

    主要状态：反爬拦截 / 网络错误（含超时）/ LLM 解析失败。
    """
    text = (message or "").strip()
    if "【反爬拦截】" in text:
        return "反爬拦截", "豆瓣可能触发了反爬机制。\n\n" + text
    if "【LLM解析失败】" in text:
        return "LLM 解析失败", "大模型结构化提取失败。\n\n" + text
    if "【解析失败】" in text or "【页面解析】" in text:
        return "解析失败", "页面内容解析失败。\n\n" + text
    if (
        "【网络错误】" in text
        or "【网络问题】" in text
        or "【请求超时】" in text
        or "超时" in text
    ):
        return "网络错误", "网络请求失败（含超时）。\n\n" + text
    return "网络错误", text or "发生未知错误，请稍后重试。"


def show_error_dialog(parent, message: str) -> None:
    """弹出错误提示框，程序继续运行，不闪退。"""
    title, body = _classify_error(message)
    box = QMessageBox(parent)
    box.setIcon(QMessageBox.Icon.Warning)
    box.setWindowTitle(title)
    box.setText(body)
    box.setStandardButtons(QMessageBox.StandardButton.Ok)
    box.exec()


# ---------------------------------------------------------------------------
# 电影卡片：海报 + 标题 + 评分
# ---------------------------------------------------------------------------

class MovieCard(QFrame):
    """列表中的单张电影卡片。"""

    clicked = Signal(object)  # Movie

    CARD_WIDTH = 160
    POSTER_HEIGHT = 220

    def __init__(self, movie: Movie, parent=None):
        super().__init__(parent)
        self.movie = movie
        self.setObjectName("movieCard")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedWidth(self.CARD_WIDTH)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Maximum)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(6)

        self.poster_label = QLabel()
        self.poster_label.setObjectName("posterLabel")
        self.poster_label.setFixedSize(self.CARD_WIDTH - 16, self.POSTER_HEIGHT)
        self.poster_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.set_poster(movie.poster_pixmap)

        self.title_label = QLabel(movie.title)
        self.title_label.setObjectName("cardTitle")
        self.title_label.setWordWrap(True)
        self.title_label.setAlignment(
            Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop
        )
        font = self.title_label.font()
        font.setBold(True)
        self.title_label.setFont(font)

        self.rating_label = QLabel(self._format_rating(movie.score))
        self.rating_label.setObjectName("cardRating")
        self.rating_label.setAlignment(Qt.AlignmentFlag.AlignHCenter)

        layout.addWidget(self.poster_label)
        layout.addWidget(self.title_label)
        layout.addWidget(self.rating_label)

    @staticmethod
    def _format_rating(rating: str) -> str:
        if not rating or rating in (PLACEHOLDER_SCORE, "0", "0.0", "未知影片"):
            return PLACEHOLDER_SCORE
        return f"★ {rating}"

    def set_poster(self, pixmap: Optional[QPixmap]) -> None:
        """更新卡片海报（可在后台下载完成后回调）。"""
        if pixmap and not pixmap.isNull():
            scaled = pixmap.scaled(
                self.poster_label.size(),
                Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                Qt.TransformationMode.SmoothTransformation,
            )
            self.poster_label.setPixmap(scaled)
        else:
            self.poster_label.setPixmap(self._placeholder_pixmap())

    def _placeholder_pixmap(self) -> QPixmap:
        w, h = self.poster_label.width(), self.poster_label.height()
        pix = QPixmap(w, h)
        pix.fill(QColor("#2a2a2e"))
        painter = QPainter(pix)
        painter.setPen(QColor("#888890"))
        font = QFont()
        font.setPointSize(11)
        painter.setFont(font)
        painter.drawText(pix.rect(), Qt.AlignmentFlag.AlignCenter, "暂无海报")
        painter.end()
        return pix

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self.movie)
        super().mousePressEvent(event)


# ---------------------------------------------------------------------------
# 详情弹窗
# ---------------------------------------------------------------------------

class MovieDetailDialog(QDialog):
    """电影详情：海报、评分、简介；缺简介时在子线程补拉。"""

    def __init__(self, movie: Movie, service: MovieService, parent=None):
        super().__init__(parent)
        self.movie = movie
        self.service = service
        self._detail_worker: Optional[MovieDetailThread] = None
        self._poster_worker: Optional[PosterLoadThread] = None

        self.setWindowTitle(movie.title or "电影详情")
        self.setMinimumSize(520, 420)
        self.resize(560, 480)

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 20, 20, 20)
        root.setSpacing(16)

        top = QHBoxLayout()
        top.setSpacing(20)

        self.poster_label = QLabel()
        self.poster_label.setFixedSize(180, 260)
        self.poster_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.poster_label.setObjectName("detailPoster")
        self._apply_poster(movie.poster_pixmap)

        info = QVBoxLayout()
        info.setSpacing(10)

        self.title_label = QLabel(movie.title)
        self.title_label.setObjectName("detailTitle")
        title_font = QFont()
        title_font.setPointSize(16)
        title_font.setBold(True)
        self.title_label.setFont(title_font)
        self.title_label.setWordWrap(True)

        self.rating_label = QLabel(self._format_rating(movie.score))
        self.rating_label.setObjectName("detailRating")
        rating_font = QFont()
        rating_font.setPointSize(13)
        self.rating_label.setFont(rating_font)

        self.status_label = QLabel("")
        self.status_label.setObjectName("detailStatus")
        self.status_label.setStyleSheet("color: #888;")

        info.addWidget(self.title_label)
        info.addWidget(self.rating_label)
        info.addWidget(self.status_label)
        info.addStretch()

        top.addWidget(self.poster_label)
        top.addLayout(info, stretch=1)

        summary_title = QLabel("简介")
        summary_font = QFont()
        summary_font.setPointSize(12)
        summary_font.setBold(True)
        summary_title.setFont(summary_font)

        self.summary_label = QLabel(movie.description or PLACEHOLDER_SUMMARY)
        self.summary_label.setObjectName("summaryBody")
        self.summary_label.setWordWrap(True)
        self.summary_label.setAlignment(
            Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft
        )
        self.summary_label.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )

        summary_scroll = QScrollArea()
        summary_scroll.setWidgetResizable(True)
        summary_scroll.setFrameShape(QFrame.Shape.NoFrame)
        summary_scroll.setWidget(self.summary_label)

        close_btn = QPushButton("关闭")
        close_btn.setFixedWidth(100)
        close_btn.clicked.connect(self.accept)

        btn_row = QHBoxLayout()
        btn_row.addStretch()
        btn_row.addWidget(close_btn)

        root.addLayout(top)
        root.addWidget(summary_title)
        root.addWidget(summary_scroll, stretch=1)
        root.addLayout(btn_row)

        # 演示模式已有简介；真实模式无简介时再拉详情
        if not movie.description and movie.detail_url and not USE_DEMO_DATA:
            self._load_detail()
        elif movie.poster_url and (not movie.poster_pixmap or movie.poster_pixmap.isNull()):
            self._load_poster(movie.poster_url)

    @staticmethod
    def _format_rating(rating: str) -> str:
        if not rating or rating in (PLACEHOLDER_SCORE, "0", "0.0", "未知影片"):
            return f"评分：{PLACEHOLDER_SCORE}"
        return f"评分：★ {rating}"

    def _apply_poster(self, pixmap: Optional[QPixmap]) -> None:
        if pixmap and not pixmap.isNull():
            scaled = pixmap.scaled(
                self.poster_label.size(),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            self.poster_label.setPixmap(scaled)
            return

        placeholder = QPixmap(self.poster_label.size())
        placeholder.fill(QColor("#2a2a2e"))
        painter = QPainter(placeholder)
        painter.setPen(QColor("#888890"))
        painter.drawText(placeholder.rect(), Qt.AlignmentFlag.AlignCenter, "暂无海报")
        painter.end()
        self.poster_label.setPixmap(placeholder)

    def _load_detail(self) -> None:
        self.status_label.setText("正在加载详情…")
        self._detail_worker = MovieDetailThread(self.service, self.movie.detail_url, self)
        self._detail_worker.finished_ok.connect(self._on_detail_ok)
        self._detail_worker.finished_error.connect(self._on_detail_error)
        self._detail_worker.start()

    def _on_detail_ok(self, detail: Movie) -> None:
        self.status_label.setText("")
        self.movie = detail
        self.setWindowTitle(detail.title)
        self.title_label.setText(detail.title)
        self.rating_label.setText(self._format_rating(detail.score))
        self.summary_label.setText(detail.description or PLACEHOLDER_SUMMARY)
        if detail.poster_pixmap:
            self._apply_poster(detail.poster_pixmap)
        elif detail.poster_url:
            self._load_poster(detail.poster_url)

    def _on_detail_error(self, message: str) -> None:
        tip = message or "加载详情失败"
        self.status_label.setText(tip)
        show_error_dialog(self, tip)

    def _load_poster(self, poster_url: str) -> None:
        self._poster_worker = PosterLoadThread(
            self.service, poster_url, key=poster_url, parent=self
        )
        self._poster_worker.finished_ok.connect(self._on_poster_ok)
        self._poster_worker.start()

    def _on_poster_ok(self, _key: str, pixmap: object) -> None:
        if isinstance(pixmap, QPixmap):
            self.movie.poster_pixmap = pixmap
            self._apply_poster(pixmap)


# ---------------------------------------------------------------------------
# 主窗口
# ---------------------------------------------------------------------------

class MainWindow(QMainWindow):
    """豆瓣热映电影工具主窗口：城市、搜索、卡片列表。"""

    def __init__(self):
        super().__init__()
        self.service = MovieService()
        self._list_worker: Optional[HotMoviesThread] = None
        self._poster_workers: list[PosterLoadThread] = []
        self._cards_by_key: dict[str, MovieCard] = {}
        self._movies: list[Movie] = []

        self.setWindowTitle("豆瓣热映电影工具")
        self.resize(900, 640)
        self.setMinimumSize(720, 480)

        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(12)

        root.addLayout(self._build_toolbar())
        root.addWidget(self._build_body(), stretch=1)

        self._apply_styles()
        self.reload_movies()

    # ----- 顶部工具栏 -----

    def _build_toolbar(self) -> QHBoxLayout:
        bar = QHBoxLayout()
        bar.setSpacing(10)

        city_label = QLabel("城市")
        self.city_combo = QComboBox()
        self.city_combo.setMinimumWidth(120)
        self.city_combo.addItems(MovieService.DEFAULT_CITIES)
        self.city_combo.currentTextChanged.connect(self._on_city_changed)

        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("搜索电影名称…")
        self.search_edit.setClearButtonEnabled(True)
        self.search_edit.returnPressed.connect(self.reload_movies)

        self.search_btn = QPushButton("搜索")
        self.search_btn.setFixedWidth(88)
        self.search_btn.clicked.connect(self.reload_movies)

        bar.addWidget(city_label)
        bar.addWidget(self.city_combo)
        bar.addWidget(self.search_edit, stretch=1)
        bar.addWidget(self.search_btn)
        return bar

    # ----- 主体：加载 / 错误 / 空 / 卡片 -----

    def _build_body(self) -> QWidget:
        self.stack = QStackedWidget()

        loading_page = QWidget()
        loading_layout = QVBoxLayout(loading_page)
        self.loading_label = QLabel("正在加载热映电影…")
        self.loading_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        loading_font = QFont()
        loading_font.setPointSize(13)
        self.loading_label.setFont(loading_font)
        loading_layout.addStretch()
        loading_layout.addWidget(self.loading_label)
        loading_layout.addStretch()

        error_page = QWidget()
        error_layout = QVBoxLayout(error_page)
        error_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.error_label = QLabel("加载失败")
        self.error_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.error_label.setWordWrap(True)
        self.error_label.setObjectName("errorLabel")
        retry_btn = QPushButton("重试")
        retry_btn.setFixedWidth(100)
        retry_btn.clicked.connect(self.reload_movies)
        error_layout.addStretch()
        error_layout.addWidget(self.error_label)
        error_layout.addSpacing(12)
        error_layout.addWidget(retry_btn, alignment=Qt.AlignmentFlag.AlignCenter)
        error_layout.addStretch()

        empty_page = QWidget()
        empty_layout = QVBoxLayout(empty_page)
        self.empty_label = QLabel("没有找到相关电影")
        self.empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        empty_layout.addStretch()
        empty_layout.addWidget(self.empty_label)
        empty_layout.addStretch()

        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setFrameShape(QFrame.Shape.NoFrame)
        self.cards_container = QWidget()
        self.cards_grid = QGridLayout(self.cards_container)
        self.cards_grid.setContentsMargins(4, 4, 4, 4)
        self.cards_grid.setHorizontalSpacing(16)
        self.cards_grid.setVerticalSpacing(20)
        self.cards_grid.setAlignment(
            Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft
        )
        self.scroll_area.setWidget(self.cards_container)

        self.stack.addWidget(loading_page)  # 0
        self.stack.addWidget(error_page)  # 1
        self.stack.addWidget(empty_page)  # 2
        self.stack.addWidget(self.scroll_area)  # 3
        return self.stack

    # ----- 业务：在子线程拉列表，主线程只刷新 UI -----

    def _on_city_changed(self, _city: str) -> None:
        self.search_edit.clear()
        self.reload_movies()

    def reload_movies(self) -> None:
        """触发一次列表加载（已有任务在跑则忽略）。"""
        if self._list_worker and self._list_worker.isRunning():
            return

        city = self.city_combo.currentText().strip()
        keyword = self.search_edit.text().strip()

        self._stop_poster_workers()
        self._set_loading(True, city=city, keyword=keyword)

        self._list_worker = HotMoviesThread(self.service, city, keyword, self)
        self._list_worker.finished_ok.connect(self._on_load_ok)
        self._list_worker.finished_error.connect(self._on_load_error)
        self._list_worker.finished.connect(self._on_list_worker_finished)
        self._list_worker.start()

    def _set_loading(self, loading: bool, city: str = "", keyword: str = "") -> None:
        self.search_btn.setEnabled(not loading)
        self.city_combo.setEnabled(not loading)
        self.search_edit.setEnabled(not loading)
        if loading:
            tip = f"正在加载「{city}」热映电影…"
            if keyword:
                tip = f"正在搜索「{keyword}」…"
            if USE_DEMO_DATA:
                tip = f"[演示] {tip}"
            self.loading_label.setText(tip)
            self.stack.setCurrentIndex(0)

    def _on_load_ok(self, movies: list) -> None:
        self._movies = list(movies)
        if not self._movies:
            self.stack.setCurrentIndex(2)
            return
        self._render_cards(self._movies)
        self.stack.setCurrentIndex(3)
        self._start_poster_downloads(self._movies)

    def _on_load_error(self, message: str) -> None:
        tip = message or "【网络错误】网络出错，请稍后重试。"
        self.error_label.setText(tip)
        self.stack.setCurrentIndex(1)
        # 子线程完整错误文案 → 弹窗三类：反爬拦截 / 网络错误 / 解析失败
        show_error_dialog(self, tip)

    def _on_list_worker_finished(self) -> None:
        self.search_btn.setEnabled(True)
        self.city_combo.setEnabled(True)
        self.search_edit.setEnabled(True)

    def _clear_cards(self) -> None:
        while self.cards_grid.count():
            item = self.cards_grid.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        self._cards_by_key.clear()

    def _render_cards(self, movies: list[Movie]) -> None:
        self._clear_cards()
        for index, movie in enumerate(movies):
            row, col = divmod(index, CARD_COLUMNS)
            card = MovieCard(movie)
            card.clicked.connect(self._on_card_clicked)
            self.cards_grid.addWidget(card, row, col)
            key = movie.detail_url or movie.poster_url or movie.title
            self._cards_by_key[key] = card

        stretch_row = (len(movies) + CARD_COLUMNS - 1) // CARD_COLUMNS
        self.cards_grid.setRowStretch(stretch_row, 1)

    def _start_poster_downloads(self, movies: list[Movie]) -> None:
        """列表展示后异步拉海报，不阻塞滚动与点击。"""
        if USE_DEMO_DATA:
            return

        for movie in movies:
            if not movie.poster_url:
                continue
            if movie.poster_pixmap and not movie.poster_pixmap.isNull():
                continue
            key = movie.detail_url or movie.poster_url or movie.title
            worker = PosterLoadThread(self.service, movie.poster_url, key=key, parent=self)
            worker.finished_ok.connect(self._on_poster_ok)
            self._poster_workers.append(worker)
            worker.start()

    def _on_poster_ok(self, key: str, pixmap: object) -> None:
        if not isinstance(pixmap, QPixmap) or pixmap.isNull():
            return
        card = self._cards_by_key.get(key)
        if card is None:
            return
        card.movie.poster_pixmap = pixmap
        card.set_poster(pixmap)

    def _stop_poster_workers(self) -> None:
        """新一轮搜索前断开旧海报回调，避免写到已销毁卡片。"""
        for worker in self._poster_workers:
            try:
                worker.finished_ok.disconnect(self._on_poster_ok)
            except (RuntimeError, TypeError):
                pass
        self._poster_workers.clear()

    def _on_card_clicked(self, movie: Movie) -> None:
        dialog = MovieDetailDialog(movie, self.service, self)
        dialog.exec()

    # ----- 样式 -----

    def _apply_styles(self) -> None:
        self.setStyleSheet(
            """
            QMainWindow, QWidget {
                background-color: #1e1e22;
                color: #e8e8ec;
                font-size: 13px;
            }
            QComboBox, QLineEdit {
                background-color: #2a2a30;
                border: 1px solid #3a3a42;
                border-radius: 6px;
                padding: 6px 10px;
                min-height: 22px;
            }
            QComboBox:hover, QLineEdit:hover {
                border-color: #5a5a66;
            }
            QComboBox::drop-down {
                border: none;
                width: 24px;
            }
            QPushButton {
                background-color: #3d7eff;
                color: white;
                border: none;
                border-radius: 6px;
                padding: 7px 14px;
                font-weight: 600;
            }
            QPushButton:hover {
                background-color: #5a91ff;
            }
            QPushButton:pressed {
                background-color: #2f66d6;
            }
            QPushButton:disabled {
                background-color: #3a3a48;
                color: #888;
            }
            QFrame#movieCard {
                background-color: #26262c;
                border: 1px solid #33333a;
                border-radius: 10px;
            }
            QFrame#movieCard:hover {
                border-color: #3d7eff;
                background-color: #2c2c34;
            }
            QLabel#cardTitle {
                color: #f0f0f4;
            }
            QLabel#cardRating {
                color: #f5a623;
            }
            QLabel#errorLabel {
                color: #ff8a8a;
                font-size: 14px;
                max-width: 420px;
            }
            QLabel#detailTitle {
                color: #f5f5f8;
            }
            QLabel#detailRating {
                color: #f5a623;
            }
            QScrollArea {
                background: transparent;
                border: none;
            }
            """
        )
