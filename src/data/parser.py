"""数据请求层 - 豆瓣页面解析。

职责：把 HTML 解析成 Movie 列表。仅依赖 bs4，不涉及 UI。
解析策略尽量宽松：字段缺失时留空，由 UI 层展示占位文案。
"""

from __future__ import annotations

import logging

from bs4 import BeautifulSoup

from models import Movie

logger = logging.getLogger(__name__)


def _text(node, default: str = "") -> str:
    """安全取出节点文本。"""
    if node is None:
        return default
    return node.get_text(strip=True) or default


def _normalize_rating(raw: str) -> str:
    """规范化评分：只保留数字与小数点，非法值返回空字符串。"""
    raw = (raw or "").strip()
    try:
        value = float(raw)
    except ValueError:
        return ""
    if value <= 0:
        return ""
    return f"{value:.1f}"


def parse_nowplaying(html: str) -> list[Movie]:
    """解析热映列表页。

    Args:
        html: 热映页 HTML。

    Returns:
        Movie 列表；解析不到时返回空列表。
    """
    if not html:
        return []

    soup = BeautifulSoup(html, "html.parser")
    movies: list[Movie] = []

    # 豆瓣热映页每个电影是一个 li.list-item，附带 data-* 属性
    items = soup.select("#nowplaying li.list-item")
    if not items:
        # 兜底：页面结构变化时按通用列表项再找一次
        items = soup.select("li.list-item")

    for item in items:
        try:
            movie = _parse_item(item)
        except Exception as exc:  # 单条解析失败不影响整体
            logger.warning("解析单条电影失败：%s", exc)
            continue
        if movie and movie.title:
            movies.append(movie)

    logger.info("解析到 %d 部电影", len(movies))
    return movies


def _parse_item(item) -> Movie:
    """解析单个 li.list-item 节点。"""
    # 片名：优先 data-title，其次 a.stitle 文本
    title = (item.get("data-title") or "").strip()
    if not title:
        title = _text(item.select_one("a.stitle, .title a, .stitle"))

    # 评分：优先 data-score，其次 span.subject-rate
    rating = _normalize_rating(item.get("data-score") or "")
    if not rating:
        rating = _normalize_rating(_text(item.select_one(".subject-rate, .rating-num")))

    # 海报：img.poster
    poster = ""
    img = item.select_one("img.poster, img")
    if img is not None:
        poster = (img.get("src") or img.get("data-src") or "").strip()

    # 详情页链接
    detail_url = ""
    link = item.select_one("a.stitle, a[href*='subject']")
    if link is not None:
        detail_url = (link.get("href") or "").strip()

    # 简介：summary 区块文字
    summary = _text(item.select_one(".summary, .intro, p"))
    if summary == "...":
        summary = ""

    # 以下字段来自 data-* 属性
    director = (item.get("data-director") or "").strip()
    actors = (item.get("data-actors") or "").strip()
    genres = (item.get("data-genres") or "").strip()
    release = (item.get("data-release") or "").strip()

    return Movie(
        title=title,
        rating=rating,
        poster=poster,
        summary=summary,
        detail_url=detail_url,
        director=director,
        actors=actors,
        genres=genres,
        release=release,
    )