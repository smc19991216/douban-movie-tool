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


def _looks_like_nowplaying_page(html: str) -> bool:
    """页面里是否还有热映列表容器：有则说明「真的没电影」，没有则多半是改版。"""
    return 'id="nowplaying"' in html or "class=\"list-item\"" in html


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
        last_anti_bot = False

        for attempt in range(MAX_RETRIES + 1):
            if attempt > 0:
                logger.info("第 %d 次重试…", attempt)
                import time

                time.sleep(RETRY_WAIT)

            result = self._client.get_text(url, referer=DOUBAN_MOVIE_BASE + "/")
            if not result.ok:
                last_error = result.error or "网络请求失败。"
                last_anti_bot = result.anti_bot
                continue  # 交给下一轮重试

            movies = self._safe_parse(result.content or "")
            if not movies:
                # 请求成功但没有解析出任何电影：
                # 可能是页面改版 / 结构变化，也可能是真的没有热映电影。
                # 用页面上是否还有 #nowplaying 容器来区分。
                if _looks_like_nowplaying_page(result.content or ""):
                    return FetchResult(is_empty=True)
                return FetchResult(
                    error="页面解析为空：豆瓣页面可能已改版，暂时无法读取热映列表。",
                    parse_failed=True,
                )

            return FetchResult(movies=self._filter(movies))

        return FetchResult(
            error=last_error or "获取数据失败，请稍后重试。",
            anti_bot=last_anti_bot,
        )

    def fetch_detail_summary(self, detail_url: str, city: str = "", title: str = "") -> str:
        """请求电影详情页并解析剧情简介。

        PC 详情页经常被豆瓣的反爬验证页拦截（返回「载入中」的 PoW 页面），
        因此 PC 页面解析不到简介时，会再用移动端详情页兜底。

        Args:
            detail_url: 详情页地址（来自热映列表，可为空）。
            city:       当前城市，仅用于构造 Referer。
            title:      片名，detail_url 为空时用于搜索详情页地址。

        Returns:
            剧情简介文本；请求失败或解析失败时返回空字符串。
        """
        if not detail_url and title:
            detail_url = self.resolve_subject_url(title)
        if not detail_url:
            return ""

        referer = self.nowplaying_url(city) if city else DOUBAN_MOVIE_BASE + "/"
        result = self._client.get_text(
            detail_url, referer=referer, timeout=DETAIL_TIMEOUT
        )
        if result.ok:
            try:
                summary = parse_detail(result.content or "").get("summary", "")
            except Exception as exc:  # 解析异常不影响弹窗展示
                logger.exception("解析详情页失败: %s", exc)
                summary = ""
            if summary:
                return summary
        else:
            logger.warning("详情页请求失败 %s: %s", detail_url, result.error)

        # 兜底：移动端详情页（更宽松，通常不带 PoW 验证）
        mobile_url = _mobile_subject_url(detail_url)
        if not mobile_url:
            return ""
        logger.info("PC 详情页无简介，尝试移动端页面：%s", mobile_url)
        mobile = self._client.get_text(
            mobile_url, referer=referer, timeout=DETAIL_TIMEOUT
        )
        if not mobile.ok:
            logger.warning("移动端详情页请求失败 %s: %s", mobile_url, mobile.error)
            return ""
        try:
            return parse_detail(mobile.content or "").get("summary", "")
        except Exception as exc:
            logger.exception("解析移动端详情页失败: %s", exc)
            return ""

    def resolve_subject_url(self, title: str) -> str:
        """按片名搜索豆瓣，返回最匹配的电影详情页地址；失败返回空字符串。"""
        title = (title or "").strip()
        if not title:
            return ""
        url = f"{DOUBAN_MOVIE_BASE}/j/subject_suggest"
        result = self._client.get_json(
            url, params={"q": title}, referer=DOUBAN_MOVIE_BASE + "/"
        )
        if not result.ok or not isinstance(result.content, list):
            return ""
        # 优先同名且类型为 movie 的第一条
        for item in result.content:
            if not isinstance(item, dict):
                continue
            if item.get("title") == title and item.get("type") == "movie":
                return (item.get("url") or "").split("?")[0]
        for item in result.content:
            if isinstance(item, dict) and item.get("type") == "movie" and item.get("url"):
                return item["url"].split("?")[0]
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


def _mobile_subject_url(detail_url: str) -> str:
    """把 PC 详情页地址转换为移动端地址：https://m.douban.com/movie/subject/<id>/"""
    import re

    match = re.search(r"/subject/(\d+)", detail_url or "")
    if not match:
        return ""
    return f"https://m.douban.com/movie/subject/{match.group(1)}/"