"""数据请求层 - 电影数据仓库（Repository）。

职责：组合 HTTP 客户端与解析器，对外提供「按城市获取热映电影」能力，
并把所有异常收敛为 FetchResult，保证调用方永远不会因网络问题崩溃。
"""

from __future__ import annotations

import logging

from config import (CITY_SLUGS, DETAIL_TIMEOUT, DOUBAN_MOVIE_BASE, MAX_RETRIES, RETRY_WAIT)
from data.http_client import HttpClient
from data.parser import parse_detail, parse_nowplaying
from models import FetchResult, Movie

logger = logging.getLogger(__name__)


class MovieRepository:
    """豆瓣电影数据仓库。"""

    def __init__(self, client: HttpClient | None = None) -> None:
        self._client = client or HttpClient()

    def close(self) -> None:
        """释放底层连接资源。"""
        self._client.close()

    def nowplaying_url(self, city: str) -> str:
        """根据城市名拼接热映页地址。"""
        slug = CITY_SLUGS.get(city, CITY_SLUGS["北京"])
        return f"{DOUBAN_MOVIE_BASE}/cinema/nowplaying/{slug}/"

    def fetch_nowplaying(self, city: str) -> FetchResult:
        """获取指定城市的热映电影。

        Args:
            city: 城市中文名，如「北京」。

        Returns:
            FetchResult：成功时包含电影列表；失败时 error 为友好提示；
            数据为空时 is_empty 为 True。
        """
        url = self.nowplaying_url(city)
        last_error = ""

        for attempt in range(MAX_RETRIES + 1):
            if attempt > 0:
                logger.info("第 %d 次重试…", attempt)
                import time

                time.sleep(RETRY_WAIT)

            result = self._client.get_text(url, referer=DOUBAN_MOVIE_BASE + "/")
            if not result.ok:
                last_error = result.error or "网络请求失败。"
                continue  # 交给下一轮重试

            movies = self._safe_parse(result.content or "")
            if not movies:
                return FetchResult(is_empty=True)

            return FetchResult(movies=self._filter(movies))

        return FetchResult(error=last_error or "获取数据失败，请稍后重试。")

    def fetch_detail_summary(self, detail_url: str, city: str = "") -> str:
        """请求电影详情页并解析剧情简介。

        Args:
            detail_url: 详情页地址（来自热映列表）。
            city:       当前城市，仅用于构造 Referer。

        Returns:
            剧情简介文本；请求失败或解析失败时返回空字符串。
        """
        if not detail_url:
            return ""

        referer = self.nowplaying_url(city) if city else DOUBAN_MOVIE_BASE + "/"
        result = self._client.get_text(
            detail_url, referer=referer, timeout=DETAIL_TIMEOUT
        )
        if not result.ok:
            logger.warning("详情页请求失败 %s: %s", detail_url, result.error)
            return ""

        try:
            return parse_detail(result.content or "").get("summary", "")
        except Exception as exc:  # 解析异常不影响弹窗展示
            logger.exception("解析详情页失败: %s", exc)
            return ""

    # ------------------------------------------------------------------
    @staticmethod
    def _safe_parse(html: str) -> list[Movie]:
        """解析 HTML，异常时返回空列表而不是抛出。"""
        try:
            return parse_nowplaying(html)
        except Exception as exc:  # 防止解析器异常导致崩溃
            logger.exception("解析热映页面失败: %s", exc)
            return []

    @staticmethod
    def _filter(movies: list[Movie]) -> list[Movie]:
        """按标题在当前城市范围内去重，并过滤空标题。"""
        seen: set[str] = set()
        result: list[Movie] = []
        for movie in movies:
            if not movie.title or movie.title in seen:
                continue
            seen.add(movie.title)
            result.append(movie)
        return result