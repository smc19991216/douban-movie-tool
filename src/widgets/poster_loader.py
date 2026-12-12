"""海报图片加载器。

职责：
- 内存缓存：同一 URL 只解码一次；
- 磁盘缓存：下载过的图片保存到 .cache/posters，下次启动直接读取；
- 异步下载：通过 PosterWorker 在子线程完成，结果经信号回到主线程；
- 并发控制：同时最多 POSTER_MAX_CONCURRENT 个下载线程，其余排队；
- 状态通知：开始 / 成功 / 失败都会发出信号，便于 UI 及时刷新。
"""

from __future__ import annotations

import hashlib
import logging
from collections import deque

from PyQt6.QtCore import QObject, pyqtSignal
from PyQt6.QtGui import QPixmap

from config import POSTER_MAX_CONCURRENT
from paths import poster_cache_dir
from workers.workers import PosterWorker

logger = logging.getLogger(__name__)


class PosterLoader(QObject):
    """统一管理海报的加载、缓存与分发。

    Signals:
        poster_loading (str): 开始下载某张海报。
        poster_ready (str, QPixmap): (海报 URL, 解码后的图片)。
        poster_failed (str): 下载或解码失败（UI 应回退到占位图）。
    """

    poster_loading = pyqtSignal(str)
    poster_ready = pyqtSignal(str, QPixmap)
    poster_failed = pyqtSignal(str)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._cache: dict[str, QPixmap] = {}
        # 正在下载的 URL -> 线程
        self._workers: dict[str, PosterWorker] = {}
        # 等待下载的 URL 队列
        self._pending: deque[str] = deque()
        # 本次下载失败过的 URL，避免反复重试
        self._failed: set[str] = set()

    # ------------------------------------------------------------------
    # 对外接口
    # ------------------------------------------------------------------
    def request(self, url: str) -> QPixmap | None:
        """请求一张海报。

        Args:
            url: 海报地址。

        Returns:
            已缓存时直接返回 QPixmap；否则返回 None，并在后台排队下载。
        """
        if not url:
            return None
        if url in self._cache:
            return self._cache[url]
        if url in self._failed or url in self._workers or url in self._pending:
            return None

        # 先尝试磁盘缓存
        cached = self._load_from_disk(url)
        if cached is not None:
            self._cache[url] = cached
            return cached

        self._pending.append(url)
        self._pump()
        return None

    def shutdown(self) -> None:
        """等待所有下载线程结束（窗口关闭时调用）。"""
        self._pending.clear()
        for worker in list(self._workers.values()):
            worker.wait(3000)
        self._workers.clear()

    # ------------------------------------------------------------------
    # 调度
    # ------------------------------------------------------------------
    def _pump(self) -> None:
        """在并发上限内启动排队中的下载任务。"""
        while self._pending and len(self._workers) < POSTER_MAX_CONCURRENT:
            url = self._pending.popleft()
            if url in self._cache or url in self._workers:
                continue

            worker = PosterWorker(url, parent=self)
            worker.loaded.connect(self._on_loaded)
            worker.finished.connect(lambda u=url: self._on_worker_finished(u))
            self._workers[url] = worker
            self.poster_loading.emit(url)
            worker.start()

    def _on_worker_finished(self, url: str) -> None:
        """线程结束后释放槽位并继续调度。"""
        self._workers.pop(url, None)
        self._pump()

    # ------------------------------------------------------------------
    # 回调
    # ------------------------------------------------------------------
    def _on_loaded(self, url: str, data: bytes) -> None:
        """后台下载完成回调（主线程执行）。"""
        if not data:
            self._failed.add(url)
            self.poster_failed.emit(url)
            return

        pixmap = QPixmap()
        if not pixmap.loadFromData(data):
            self._failed.add(url)
            self.poster_failed.emit(url)
            return

        self._cache[url] = pixmap
        self._save_to_disk(url, data)
        self.poster_ready.emit(url, pixmap)

    # ------------------------------------------------------------------
    # 磁盘缓存
    # ------------------------------------------------------------------
    @staticmethod
    def _cache_file(url: str):
        """根据 URL 计算磁盘缓存文件路径。"""
        name = hashlib.md5(url.encode("utf-8")).hexdigest() + ".img"
        return poster_cache_dir() / name

    def _load_from_disk(self, url: str) -> QPixmap | None:
        """读取磁盘缓存。"""
        path = self._cache_file(url)
        if not path.exists():
            return None
        pixmap = QPixmap(str(path))
        return None if pixmap.isNull() else pixmap

    def _save_to_disk(self, url: str, data: bytes) -> None:
        """写入磁盘缓存。"""
        try:
            self._cache_file(url).write_bytes(data)
        except OSError as exc:
            logger.warning("写海报缓存失败: %s", exc)