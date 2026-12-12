"""后台工作线程。

所有网络请求（电影列表、海报下载）都放在 QThread 中执行，
避免阻塞 UI 主线程导致界面卡顿。
"""

from __future__ import annotations

import logging
import time

from PyQt6.QtCore import QThread, pyqtSignal

from config import IMAGE_MAX_RETRIES, IMAGE_RETRY_WAIT, IMAGE_TIMEOUT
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

    def __init__(self, service: MovieService, city: str, parent=None, force_refresh: bool = False) -> None:
        super().__init__(parent)
        self._service = service
        self._city = city
        self._force_refresh = force_refresh

    def run(self) -> None:  # noqa: D401 - QThread 入口
        try:
            result: FetchResult = self._service.load_city(
                self._city, force_refresh=self._force_refresh
            )
        except Exception as exc:  # 兜底，保证线程不会静默崩溃
            logger.exception("加载电影异常: %s", exc)
            result = FetchResult(error=f"加载失败：{exc}")
        self.finished_ok.emit(result)


class PosterWorker(QThread):
    """下载单张海报图片的线程。

    - 携带图片专用请求头（Accept: image/*、Sec-Fetch-Dest: image）与 Referer，
      规避豆瓣图片防盗链；
    - 失败后按递增间隔重试，最多 IMAGE_MAX_RETRIES 次；
    - 下载失败时发出空 bytes，由 UI 保留「暂无海报」占位。

    Signals:
        loaded (str, bytes): (海报 URL, 图片二进制)；失败时二进制为空。
    """

    loaded = pyqtSignal(str, bytes)

    # 图片请求头：模拟浏览器加载 <img> 时的请求
    _IMAGE_HEADERS = {
        "Accept": "image/avif,image/webp,image/apng,image/svg+xml,image/*,*/*;q=0.8",
        "Sec-Fetch-Dest": "image",
        "Sec-Fetch-Mode": "no-cors",
        "Sec-Fetch-Site": "cross-site",
    }

    def __init__(self, url: str, referer: str = "", parent=None) -> None:
        super().__init__(parent)
        self._url = url
        self._referer = referer or "https://movie.douban.com/"

    def run(self) -> None:
        data = b""
        for attempt in range(IMAGE_MAX_RETRIES + 1):
            if attempt > 0:
                # 递增等待，避免连续失败时高频请求
                time.sleep(IMAGE_RETRY_WAIT * attempt)
                logger.info("海报重试 %d/%d: %s", attempt, IMAGE_MAX_RETRIES, self._url)

            data = self._download()
            if data:
                break

        self.loaded.emit(self._url, data)

    def _download(self) -> bytes:
        """执行一次下载，失败返回空 bytes。"""
        try:
            client = HttpClient()
            try:
                result = client.get_bytes(
                    self._url,
                    referer=self._referer,
                    timeout=IMAGE_TIMEOUT,
                    extra_headers=self._IMAGE_HEADERS,
                    polite_delay=False,  # 图片数量多，由并发数限制请求频率
                )
            finally:
                client.close()
            if result.ok and isinstance(result.content, bytes):
                return result.content
            logger.warning("下载海报失败 %s: %s", self._url, result.error)
        except Exception as exc:
            logger.warning("下载海报异常 %s: %s", self._url, exc)
        return b""


class DetailSummaryWorker(QThread):
    """请求电影详情页并解析剧情简介的线程。

    Signals:
        finished_ok (str): 简介文本；失败时为空字符串。
    """

    finished_ok = pyqtSignal(str)

    def __init__(self, service: MovieService, movie, parent=None) -> None:
        super().__init__(parent)
        self._service = service
        self._movie = movie

    def run(self) -> None:
        try:
            summary = self._service.fetch_summary(self._movie)
        except Exception as exc:  # 兜底，线程不静默崩溃
            logger.exception("获取剧情简介异常: %s", exc)
            summary = ""
        self.finished_ok.emit(summary)