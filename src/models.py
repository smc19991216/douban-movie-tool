"""数据模型层：纯数据类，不依赖任何 UI 或网络库。"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Movie:
    """一部电影的数据。

    Attributes:
        title:      电影名称。
        rating:     评分文本（如 "8.5"），为空表示暂无评分。
        poster:     海报图片地址，为空表示暂无海报。
        summary:    剧情简介，可为空。
        detail_url: 详情页地址（可选）。
        director:   导演信息（来自热映列表）。
        actors:     主演信息（来自热映列表）。
        genres:     类型信息（来自热映列表）。
        release:    上映日期（来自热映列表）。
    """

    title: str
    rating: str = ""
    poster: str = ""
    summary: str = ""
    detail_url: str = ""
    director: str = ""
    actors: str = ""
    genres: str = ""
    release: str = ""
    subject_id: str = ""

    def info_line(self) -> str:
        """拼装一行简要信息（导演 / 主演 / 类型），空字段自动跳过。"""
        parts: list[str] = []
        if self.director:
            parts.append(f"导演：{self.director}")
        if self.actors:
            parts.append(f"主演：{self.actors}")
        if self.genres:
            parts.append(f"类型：{self.genres}")
        if self.release:
            parts.append(f"上映：{self.release}")
        return "  |  ".join(parts)


@dataclass
class FetchResult:
    """一次数据请求的结果。

    Attributes:
        movies:   电影列表（成功时非空）。
        error:    面向用户的友好错误文案；为空表示成功。
        is_empty: 请求成功但数据为空。
    """

    movies: list[Movie] = field(default_factory=list)
    error: str = ""
    is_empty: bool = False
    parse_failed: bool = False
    anti_bot: bool = False
    # 访问受限时降级展示的本地缓存数据
    from_cache: bool = False
    cache_time: str = ""

    @property
    def ok(self) -> bool:
        """是否拿到可展示的数据（含降级缓存）。"""
        if self.from_cache:
            return bool(self.movies)
        return not self.error and not self.is_empty and not self.parse_failed

    @property
    def error_kind(self) -> str:
        """错误分类：network（网络失败）/ anti_bot（被反爬）/ parse（页面改版解析为空）。"""
        if self.parse_failed:
            return "parse"
        if self.error:
            return "anti_bot" if self.anti_bot else "network"
        return ""