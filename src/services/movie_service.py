"""业务逻辑层 - 电影服务。

职责：
- 编排数据仓库（拉取某城市热映电影）；
- 在当前城市数据范围内做关键字搜索；
- 缓存最近一次结果，避免搜索时重复请求网络。

本层不依赖任何 UI 框架，便于单独测试。
"""

from __future__ import annotations

import logging

from data.repository import MovieRepository
from models import FetchResult, Movie

logger = logging.getLogger(__name__)


class MovieService:
    """电影业务服务。"""

    def __init__(self, repository: MovieRepository | None = None) -> None:
        self._repo = repository or MovieRepository()
        # 最近一次拉取的城市与结果
        self._city: str = ""
        self._movies: list[Movie] = []
        # 详情简介缓存：key 为详情链接或片名
        self._summary_cache: dict[str, str] = {}

    def close(self) -> None:
        """释放资源。"""
        self._repo.close()

    @property
    def current_city(self) -> str:
        return self._city

    @property
    def current_movies(self) -> list[Movie]:
        return list(self._movies)

    def load_city(self, city: str) -> FetchResult:
        """加载某城市的热映电影并缓存。

        Args:
            city: 城市中文名。

        Returns:
            FetchResult。
        """
        logger.info("加载城市热映: %s", city)
        result = self._repo.fetch_nowplaying(city)
        if result.ok:
            self._city = city
            self._movies = result.movies
        return result

    def fetch_summary(self, movie: Movie) -> str:
        """获取电影剧情简介（缓存，避免重复请求）。

        Args:
            movie: 电影数据。

        Returns:
            简介文本；失败时返回空字符串。
        """
        key = movie.detail_url or movie.title
        if key in self._summary_cache:
            return self._summary_cache[key]

        summary = self._repo.fetch_detail_summary(
            movie.detail_url, city=self._city
        )
        if summary:
            self._summary_cache[key] = summary
        return summary

    def search(self, keyword: str) -> list[Movie]:
        """在当前城市已加载的数据中搜索电影。

        Args:
            keyword: 搜索关键字（电影名称片段），可为空。

        Returns:
            匹配的 Movie 列表；关键字为空时返回全部。
        """
        keyword = (keyword or "").strip().lower()
        if not keyword:
            return list(self._movies)
        return [m for m in self._movies if keyword in m.title.lower()]