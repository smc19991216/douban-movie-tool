"""业务逻辑层 - 电影服务。

职责：
- 编排数据仓库（拉取某城市热映电影）；
- 在当前城市数据范围内做关键字搜索；
- 缓存最近一次结果，避免搜索时重复请求网络。

本层不依赖任何 UI 框架，便于单独测试。
"""

from __future__ import annotations

import json
import logging
import time
from dataclasses import asdict

from data.repository import MovieRepository
from models import FetchResult, Movie
from paths import city_cache_file

logger = logging.getLogger(__name__)

# 城市列表缓存有效期（秒）
CITY_CACHE_TTL = 30 * 60
# 本地磁盘缓存：豆瓣访问受限时可降级展示旧数据，不设过期


class MovieService:
    """电影业务服务。"""

    def __init__(self, repository: MovieRepository | None = None) -> None:
        self._repo = repository or MovieRepository()
        # 最近一次拉取的城市与结果
        self._city: str = ""
        self._movies: list[Movie] = []
        # 详情简介缓存：key 为详情链接或片名
        self._summary_cache: dict[str, str] = {}
        # 城市列表缓存：city -> (时间戳, FetchResult)
        self._city_cache: dict[str, tuple[float, FetchResult]] = {}
        # 本地磁盘缓存（跨启动）：city -> (时间戳, [Movie...])
        self._disk_cache: dict[str, tuple[float, list[Movie]]] = self._load_disk_cache()

    def close(self) -> None:
        """释放资源。"""
        self._repo.close()

    @property
    def current_city(self) -> str:
        return self._city

    @property
    def current_movies(self) -> list[Movie]:
        return list(self._movies)

    def load_city(self, city: str, force_refresh: bool = False) -> FetchResult:
        """加载某城市的热映电影并缓存。

        城市列表缓存 CITY_CACHE_TTL 秒内有效：切换城市命中缓存时不再请求豆瓣；
        刷新按钮传 force_refresh=True 强制绕过缓存。

        Args:
            city:          城市中文名。
            force_refresh: 是否强制重新请求。

        Returns:
            FetchResult。
        """
        if not force_refresh:
            cached = self._city_cache.get(city)
            if cached and time.time() - cached[0] < CITY_CACHE_TTL:
                logger.info("命中城市缓存: %s", city)
                result = cached[1]
                self._city = city
                self._movies = result.movies
                return result

        logger.info("加载城市热映: %s", city)
        result = self._repo.fetch_nowplaying(city)
        if result.ok:
            self._city = city
            self._movies = result.movies
            self._city_cache[city] = (time.time(), result)
            self._save_disk_cache(city, result.movies)
            return result

        # 访问受限 / 网络失败：尝试用本地磁盘缓存降级
        fallback = self._disk_cache.get(city)
        if fallback and fallback[1]:
            saved_at, movies = fallback
            when = time.strftime("%m-%d %H:%M", time.localtime(saved_at))
            logger.info("访问受限，降级使用本地缓存: %s（%s）", city, when)
            degraded = FetchResult(
                movies=movies,
                error=result.error,
                anti_bot=result.anti_bot,
                from_cache=True,
                cache_time=when,
            )
            self._city = city
            self._movies = movies
            self._city_cache[city] = (time.time(), degraded)
            return degraded
        return result

    # ------------------------------------------------------------------
    # 本地磁盘缓存（JSON）
    # ------------------------------------------------------------------
    def _load_disk_cache(self) -> dict[str, tuple[float, list[Movie]]]:
        """读取 .cache/city_cache.json；文件不存在或损坏时返回空字典。"""
        path = city_cache_file()
        if not path.exists():
            return {}
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            logger.warning("读取城市缓存失败: %s", exc)
            return {}
        cache: dict[str, tuple[float, list[Movie]]] = {}
        for city, entry in (raw or {}).items():
            try:
                ts = float(entry.get("ts", 0))
                movies = [Movie(**m) for m in entry.get("movies", [])]
            except (TypeError, AttributeError, ValueError):
                continue
            cache[city] = (ts, movies)
        return cache

    def _save_disk_cache(self, city: str, movies: list[Movie]) -> None:
        """把最新结果写入 .cache/city_cache.json（失败只记日志）。"""
        self._disk_cache[city] = (time.time(), movies)
        data = {
            name: {"ts": ts, "movies": [asdict(m) for m in items]}
            for name, (ts, items) in self._disk_cache.items()
        }
        try:
            city_cache_file().write_text(
                json.dumps(data, ensure_ascii=False), encoding="utf-8"
            )
        except OSError as exc:
            logger.warning("写入城市缓存失败: %s", exc)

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
            movie.detail_url, city=self._city, title=movie.title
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