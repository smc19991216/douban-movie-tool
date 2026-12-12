"""电影相关后台线程。

GUI 只负责发任务、收信号；LangGraph / 网络 / LLM 一律在 QThread.run 中执行，
避免阻塞 UI。
"""

from __future__ import annotations

from typing import Optional

from PySide6.QtCore import QThread, Signal
from PySide6.QtGui import QPixmap

from models import Movie
from service.movie_service import MovieService


class HotMoviesThread(QThread):
    """后台加载热映列表。"""

    # list[Movie]
    finished_ok = Signal(list)
    finished_error = Signal(str)

    def __init__(
        self,
        service: MovieService,
        city: str,
        keyword: str = "",
        parent=None,
    ):
        super().__init__(parent)
        self._service = service
        self._city = city
        self._keyword = keyword

    def run(self) -> None:
        try:
            # 演示模式：service 直接返回；真实模式：内部 invoke LangGraph
            movies, err = self._service.fetch_hot_movies(self._city, self._keyword)
            if err:
                self.finished_error.emit(err)
            else:
                self.finished_ok.emit(movies)
        except Exception as exc:  # noqa: BLE001 — 线程兜底，完整传到 UI 弹窗
            self.finished_error.emit(f"【网络错误】加载热映失败：{exc}")


class MovieDetailThread(QThread):
    """后台加载单部电影详情。"""

    finished_ok = Signal(object)  # Movie
    finished_error = Signal(str)

    def __init__(self, service: MovieService, detail_url: str, parent=None):
        super().__init__(parent)
        self._service = service
        self._detail_url = detail_url

    def run(self) -> None:
        try:
            movie, err = self._service.fetch_movie_detail(self._detail_url)
            if err or movie is None:
                self.finished_error.emit(err or "未获取到详情")
            else:
                self.finished_ok.emit(movie)
        except Exception as exc:  # noqa: BLE001
            self.finished_error.emit(f"加载详情失败：{exc}")


class PosterLoadThread(QThread):
    """后台下载海报并转成 QPixmap。"""

    # (detail_url 或 poster_url 标识, QPixmap)
    finished_ok = Signal(str, object)
    finished_error = Signal(str, str)  # (key, message)

    def __init__(
        self,
        service: MovieService,
        poster_url: str,
        key: str,
        parent=None,
    ):
        super().__init__(parent)
        self._service = service
        self._poster_url = poster_url
        self._key = key

    def run(self) -> None:
        try:
            data, err = self._service.fetch_poster_bytes(self._poster_url)
            if err or not data:
                self.finished_error.emit(self._key, err or "海报为空")
                return

            pixmap = QPixmap()
            if not pixmap.loadFromData(data):
                self.finished_error.emit(self._key, "海报图片解析失败")
                return

            self.finished_ok.emit(self._key, pixmap)
        except Exception as exc:  # noqa: BLE001
            self.finished_error.emit(self._key, f"下载海报失败：{exc}")
