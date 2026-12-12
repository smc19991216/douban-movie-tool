"""后台工作线程。

所有网络请求（电影列表、海报下载）都放在 QThread 中执行，
避免阻塞 UI 主线程导致界面卡顿。
"""

from __future__ import annotations

import logging

from PyQt6.QtCore import QThread, pyqtSignal

from config import IMAGE_TIMEOUT
from data.http_client import HttpClient
from models import FetchResult
from services.movie_service import MovieService

logger = logging.getLogger(__name__)


class MovieFetchWorker(QThread):
    """拉取某城市热映电影的线程。

    Signals:
        finished_ok (FetchResult): 请求结束（成功或失败都会发出）。
    """

    finished_ok = pyqtSignal(object)

    def __init__(self, service: MovieService, city: str, parent=None) -> None:
        super().__init__(parent)
        self._service = service
        self._city = city

    def run(self) -> None:  # noqa: D401 - QThread 入口
        try:
            result: FetchResult = self._service.load_city(self._city)
        except Exception as exc:  # 兜底，保证线程不会静默崩溃
            logger.exception("加载电影异常: %s", exc)
            result = FetchResult(error=f"加载失败：{exc}")
        self.finished_ok.emit(result)


class PosterWorker(QThread):
    """下载单张海报图片的线程。

    Signals:
        loaded (str, bytes): (海报 URL, 图片二进制)；失败时二进制为空。
    """

    loaded = pyqtSignal(str, bytes)

    def __init__(self, url: str, parent=None) -> None:
        super().__init__(parent)
        self._url = url

    def run(self) -> None:
        try:
            client = HttpClient()
            try:
                result = client.get_bytes(
                    self._url, referer="https://movie.douban.com/", timeout=IMAGE_TIMEOUT
                )
            finally:
                client.close()
            data = result.content if result.ok and isinstance(result.content, bytes) else b""
        except Exception as exc:
            logger.warning("下载海报失败 %s: %s", self._url, exc)
            data = b""
        self.loaded.emit(self._url, data)