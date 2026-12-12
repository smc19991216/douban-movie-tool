"""海报图片加载器。

- 内存缓存：同一 URL 只解码一次；
- 磁盘缓存：下载过的图片保存到 .cache/posters，下次启动直接读取；
- 异步下载：通过 PosterWorker 在子线程完成，结果经信号回到主线程。
"""

from __future__ import annotations

import hashlib
import logging

from PyQt6.QtCore import QObject, pyqtSignal
from PyQt6.QtGui import QPixmap

from paths import poster_cache_dir
from workers.workers import PosterWorker

logger = logging.getLogger(__name__)


class PosterLoader(QObject):
    """统一管理海报的加载、缓存与分发。

    Signals:
        poster_ready (str, QPixmap): (海报 URL, 解码后的图片)。
    """

    poster_ready = pyqtSignal(str, QPixmap)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._cache: dict[str, QPixmap] = {}
        self._workers: dict[str, PosterWorker] = {}
        self._failed: set[str] = set()

    # ------------------------------------------------------------------
    def request(self, url: str) -> QPixmap | None:
        """请求一张海报。

        Returns:
            已缓存时直接返回 QPixmap；否则返回 None 并触发后台下载。
        """
        if not url:
            return None
        if url in self._cache:
            return self._cache[url]
        if url in self._failed or url in self._workers:
            return None

        # 先尝试磁盘缓存
        cached = self._load_from_disk(url)
        if cached is not None:
            self._cache[url] = cached
            return cached

        worker = PosterWorker(url, self)
        worker.loaded.connect(self._on_loaded)
        worker.finished.connect(lambda w=worker: self._workers.pop(url, None))
        self._workers[url] = worker
        worker.start()
        return None

    # ------------------------------------------------------------------
    def _on_loaded(self, url: str, data: bytes) -> None:
        """后台下载完成回调（主线程执行）。"""
        if not data:
            self._failed.add(url)
            return
        pixmap = QPixmap()
        if not pixmap.loadFromData(data):
            self._failed.add(url)
            return
        self._cache[url] = pixmap
        self._save_to_disk(url, data)
        self.poster_ready.emit(url, pixmap)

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

    def shutdown(self) -> None:
        """等待所有下载线程结束（窗口关闭时调用）。"""
        for worker in list(self._workers.values()):
            worker.wait(3000)
        self._workers.clear()