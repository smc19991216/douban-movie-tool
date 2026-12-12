"""主窗口：顶部工具栏 + 电影网格 + 加载 / 提示状态。"""

from __future__ import annotations

import logging

from PyQt6.QtCore import QTimer, Qt
from PyQt6.QtGui import QPixmap
from PyQt6.QtWidgets import (
    QComboBox,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from config import APP_NAME, APP_VERSION, CITY_LIST, DEFAULT_CITY
from models import FetchResult, Movie
from services.movie_service import MovieService
from ui.detail_dialog import MovieDetailDialog
from ui.styles import DARK_QSS
from widgets.loading_overlay import LoadingOverlay
from widgets.message_view import MessageView
from widgets.movie_card import MovieCard
from widgets.poster_loader import PosterLoader
from workers.workers import DetailSummaryWorker, MovieFetchWorker

logger = logging.getLogger(__name__)

# 网格参数
GRID_SPACING = 18
GRID_MARGIN = 16
MAX_COLUMNS = 4
SEARCH_DEBOUNCE_MS = 250


class MainWindow(QMainWindow):
    """应用主窗口。"""

    def __init__(self, service: MovieService | None = None) -> None:
        super().__init__()
        self._service = service or MovieService()
        self._poster_loader = PosterLoader(self)
        self._worker: MovieFetchWorker | None = None
        self._request_token = 0
        self._cards: list[MovieCard] = []
        self._visible_movies: list[Movie] = []

        self.setWindowTitle(f"{APP_NAME} v{APP_VERSION}")
        self.resize(1000, 760)
        self.setMinimumSize(560, 480)

        self._build_ui()
        self._connect_signals()
        self.setStyleSheet(DARK_QSS)

        # 启动后自动加载默认城市
        QTimer.singleShot(0, lambda: self._load_city(DEFAULT_CITY))

    # ==================================================================
    # UI 构建
    # ==================================================================
    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        root.addWidget(self._build_top_bar())

        # 内容区：网格 / 加载 / 提示 三选一
        self._stack = QStackedWidget()
        self._stack.addWidget(self._build_grid_page())   # index 0
        self._loading = LoadingOverlay()
        self._stack.addWidget(self._loading)              # index 1
        self._message = MessageView()
        self._stack.addWidget(self._message)              # index 2
        root.addWidget(self._stack, stretch=1)

        self.statusBar().showMessage("就绪")

    def _build_top_bar(self) -> QWidget:
        """顶部栏：标题、城市下拉、搜索框、刷新按钮。"""
        bar = QWidget()
        bar.setObjectName("TopBar")
        bar.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        layout = QHBoxLayout(bar)
        layout.setContentsMargins(20, 14, 20, 14)
        layout.setSpacing(12)

        title = QLabel(APP_NAME)
        title.setObjectName("AppTitle")
        layout.addWidget(title)

        self._city_combo = QComboBox()
        self._city_combo.addItems(CITY_LIST)
        self._city_combo.setCurrentText(DEFAULT_CITY)
        self._city_combo.setToolTip("切换城市")
        layout.addWidget(self._city_combo)

        self._search_edit = QLineEdit()
        self._search_edit.setPlaceholderText("搜索当前城市的电影…")
        self._search_edit.setClearButtonEnabled(True)
        layout.addWidget(self._search_edit, stretch=1)

        self._refresh_btn = QPushButton("刷新")
        self._refresh_btn.setObjectName("GhostButton")
        self._refresh_btn.setToolTip("重新加载当前城市")
        layout.addWidget(self._refresh_btn)

        return bar

    def _build_grid_page(self) -> QWidget:
        """可滚动的电影网格区域。"""
        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )

        container = QWidget()
        outer = QVBoxLayout(container)
        outer.setContentsMargins(GRID_MARGIN, GRID_MARGIN, GRID_MARGIN, GRID_MARGIN)

        self._grid = QGridLayout()
        self._grid.setSpacing(GRID_SPACING)
        self._grid.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignHCenter)
        outer.addLayout(self._grid)
        outer.addStretch(1)

        self._scroll.setWidget(container)
        return self._scroll

    def _connect_signals(self) -> None:
        self._city_combo.currentTextChanged.connect(self._on_city_changed)
        self._refresh_btn.clicked.connect(
            lambda: self._load_city(self._city_combo.currentText(), force_refresh=True)
        )
        self._poster_loader.poster_loading.connect(self._on_poster_loading)
        self._poster_loader.poster_ready.connect(self._on_poster_ready)
        self._poster_loader.poster_failed.connect(self._on_poster_failed)

        # 搜索防抖：停止输入 250ms 后再过滤
        self._search_timer = QTimer(self)
        self._search_timer.setSingleShot(True)
        self._search_timer.setInterval(SEARCH_DEBOUNCE_MS)
        self._search_timer.timeout.connect(self._apply_search)
        self._search_edit.textChanged.connect(lambda _: self._search_timer.start())

        # 窗口尺寸变化 → 重新计算列数
        self._resize_timer = QTimer(self)
        self._resize_timer.setSingleShot(True)
        self._resize_timer.setInterval(120)
        self._resize_timer.timeout.connect(self._relayout_grid)
        self._scroll.viewport().installEventFilter(self)

    # ==================================================================
    # 数据加载
    # ==================================================================
    def _load_city(self, city: str, force_refresh: bool = False) -> None:
        """发起某城市的数据请求（子线程）。"""
        if self._worker is not None and self._worker.isRunning():
            # 上一次请求还在进行，忽略本次（避免并发轰炸豆瓣）
            self.statusBar().showMessage("正在加载中，请稍候…")
            return

        # 清空搜索框，避免旧关键字影响新城市
        if city != self._service.current_city:
            self._search_edit.blockSignals(True)
            self._search_edit.clear()
            self._search_edit.blockSignals(False)

        self._request_token += 1
        token = self._request_token

        self._stack.setCurrentIndex(1)
        self._loading.set_hint(f"正在加载「{city}」热映电影…")
        self._refresh_btn.setEnabled(False)
        self.statusBar().showMessage(f"正在加载「{city}」…")

        worker = MovieFetchWorker(self._service, city, self, force_refresh=force_refresh)
        worker.finished_ok.connect(lambda result, t=token, c=city: self._on_fetch_done(t, c, result))
        worker.finished.connect(self._on_worker_finished)
        self._worker = worker
        worker.start()

    def _on_worker_finished(self) -> None:
        self._refresh_btn.setEnabled(True)

    def _on_fetch_done(self, token: int, city: str, result: FetchResult) -> None:
        """子线程结果回到主线程。"""
        if token != self._request_token:
            return  # 过期结果（城市已切换），丢弃

        if result.error and not result.from_cache:
            kind = result.error_kind
            if kind == "anti_bot":
                icon, title = "🛡️", "访问被限制"
                detail = (
                    f"{result.error}\n\n"
                    "建议：稍等几分钟再点「刷新」，或切换其他城市；"
                    "如果您之前加载过该城市，会自动展示本地缓存。"
                )
            elif kind == "parse":
                icon, title = "🧩", "页面解析失败"
                detail = result.error
            else:
                icon, title = "📡", "网络连接失败"
                detail = result.error
            self._show_message(icon, title, detail)
            self.statusBar().showMessage(title)
            return

        if result.is_empty or not result.movies:
            self._show_message(
                "🎬",
                "暂无数据",
                f"「{city}」当前没有可展示的热映电影，可能页面结构变化或暂未上映。",
            )
            self.statusBar().showMessage("暂无数据")
            return

        self._render_movies(result.movies)
        self._stack.setCurrentIndex(0)
        if result.from_cache:
            self.statusBar().showMessage(
                f"「{city}」访问受限，已展示本地缓存（{result.cache_time}，"
                f"{len(result.movies)} 部）。稍后可点「刷新」重试"
            )
        else:
            self.statusBar().showMessage(
                f"「{city}」共 {len(result.movies)} 部热映电影"
            )

    # ==================================================================
    # 网格渲染
    # ==================================================================
    def _render_movies(self, movies: list[Movie]) -> None:
        """清空并重新渲染电影卡片。"""
        self._clear_grid()
        self._visible_movies = movies
        for movie in movies:
            card = MovieCard(movie)
            card.clicked.connect(self._open_detail)
            self._cards.append(card)
            # 海报：命中缓存立即显示，否则排队异步下载
            if movie.poster:
                cached = self._poster_loader.request(movie.poster)
                if cached is not None:
                    card.set_poster(cached)
        self._relayout_grid()

    def _clear_grid(self) -> None:
        for card in self._cards:
            self._grid.removeWidget(card)
            card.deleteLater()
        self._cards.clear()

    def _columns(self) -> int:
        """根据可用宽度计算列数（最多 4 列，窗口变窄时自适应减少）。"""
        if not self._cards:
            return MAX_COLUMNS
        card_width = self._cards[0].sizeHint().width()
        available = self._scroll.viewport().width() - GRID_MARGIN * 2
        columns = max(1, (available + GRID_SPACING) // (card_width + GRID_SPACING))
        return int(min(MAX_COLUMNS, columns))


    def _relayout_grid(self) -> None:
        """按当前列数重新摆放卡片。"""
        columns = self._columns()
        for index, card in enumerate(self._cards):
            self._grid.addWidget(card, index // columns, index % columns)

    def eventFilter(self, obj, event):  # noqa: N802 - Qt 命名
        """监听滚动区域尺寸变化以重新排版。"""
        if obj is self._scroll.viewport() and event.type() == event.Type.Resize:
            self._resize_timer.start()
        return super().eventFilter(obj, event)

    def _on_poster_loading(self, url: str) -> None:
        """海报开始下载：及时刷新卡片状态。"""
        for card in self._cards:
            if card.movie.poster == url:
                card.set_poster_loading()

    def _on_poster_ready(self, url: str, pixmap: QPixmap) -> None:
        """海报下载完成后刷新对应卡片。"""
        for card in self._cards:
            if card.movie.poster == url:
                card.set_poster(pixmap)

    def _on_poster_failed(self, url: str) -> None:
        """海报加载失败（含防盗链拦截）：回退到占位图。"""
        for card in self._cards:
            if card.movie.poster == url:
                card.set_poster_failed()
        logger.info("海报加载失败，已回退占位：%s", url)

    # ==================================================================
    # 搜索
    # ==================================================================
    def _apply_search(self) -> None:
        """在当前城市数据范围内按关键字过滤。

        无结果时不替换网格（否则用户回不到列表），
        只在状态栏提示；清空关键字后自动恢复完整列表。
        """
        if not self._service.current_movies:
            return  # 当前城市还没加载完成

        keyword = self._search_edit.text().strip()
        matches = self._service.search(keyword)

        if not matches:
            # 关键字非空且无结果：保留网格，仅提示
            self._stack.setCurrentIndex(0)
            self.statusBar().showMessage(
                f"没有名称包含「{keyword}」的电影，清空搜索框可恢复列表"
            )
            return

        self._render_movies(matches)
        self._stack.setCurrentIndex(0)
        if keyword:
            self.statusBar().showMessage(f"搜索「{keyword}」：{len(matches)} 个结果")
        else:
            self.statusBar().showMessage(
                f"「{self._service.current_city}」共 {len(matches)} 部热映电影"
            )

    # ==================================================================
    # 详情弹窗
    # ==================================================================
    def _open_detail(self, movie: Movie) -> None:
        """打开详情弹窗：异步补上海报，并按详情链接单独请求剧情简介。"""
        dialog = MovieDetailDialog(movie, self)

        # ---------- 海报 ----------
        pixmap = self._poster_loader.request(movie.poster) if movie.poster else None
        if pixmap is not None:
            dialog.set_poster(pixmap)
        elif movie.poster:
            def _fill(url: str, pm: QPixmap) -> None:
                if url == movie.poster:
                    dialog.set_poster(pm)

            def _failed(url: str) -> None:
                # 防盗链等失败场景：保留「暂无海报」占位
                if url == movie.poster:
                    logger.info("详情海报加载失败：%s", url)

            self._poster_loader.poster_ready.connect(_fill)
            self._poster_loader.poster_failed.connect(_failed)
            dialog.finished.connect(lambda _: self._disconnect_detail_signals(_fill, _failed))

        # ---------- 剧情简介 ----------
        self._summary_worker: DetailSummaryWorker | None = None
        if movie.summary:
            dialog.set_summary(movie.summary)
        elif movie.detail_url or movie.title:
            # 没有详情链接时，服务层会用片名搜索详情页兜底
            dialog.set_summary_loading()
            worker = DetailSummaryWorker(self._service, movie, self)
            closed = {"value": False}
            dialog.finished.connect(lambda _: closed.__setitem__("value", True))

            def _on_summary(summary: str) -> None:
                # 弹窗已关闭则丢弃结果，避免操作已销毁的控件
                if closed["value"]:
                    return
                dialog.set_summary(summary)
                dialog.scroll_summary_to_top()

            worker.finished_ok.connect(_on_summary)
            self._summary_worker = worker
            worker.start()
        else:
            dialog.set_summary_unavailable()

        dialog.exec()

        # 弹窗关闭：等待简介线程结束，避免悬空回调
        if self._summary_worker is not None:
            self._summary_worker.wait(3000)
            self._summary_worker = None

    def _disconnect_detail_signals(self, *slots) -> None:
        """详情弹窗关闭后断开临时信号。"""
        for signal, slot in (
            (self._poster_loader.poster_ready, slots[0]),
            (self._poster_loader.poster_failed, slots[1]),
        ):
            try:
                signal.disconnect(slot)
            except TypeError:
                pass

    # ==================================================================
    # 辅助
    # ==================================================================
    def _show_message(self, icon: str, title: str, detail: str) -> None:
        self._message.show_message(icon, title, detail)
        self._stack.setCurrentIndex(2)

    def _on_city_changed(self, city: str) -> None:
        """城市下拉切换。"""
        if city:
            self._load_city(city)

    def closeEvent(self, event) -> None:  # noqa: N802 - Qt 命名
        """窗口关闭时等待线程结束并释放资源。"""
        if self._worker is not None and self._worker.isRunning():
            self._worker.wait(5000)
        self._poster_loader.shutdown()
        self._service.close()
        super().closeEvent(event)