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

    # 详情页链接：优先 a[href*=subject]（真实热映页的标题链接没有 stitle class），
    # 其次带 .stitle 的链接
    detail_url = ""
    link = item.select_one("a[href*='subject']") or item.select_one("a.stitle")
    if link is not None:
        detail_url = (link.get("href") or "").strip()
        # 去掉 ?from=playing_poster 之类的追踪参数，便于缓存与同源比对
        detail_url = detail_url.split("?")[0]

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
        subject_id=(item.get("data-subject") or "").strip(),
    )

# ---------------------------------------------------------------------------
# 详情页解析
# ---------------------------------------------------------------------------
def parse_detail(html: str) -> dict[str, str]:
    """解析电影详情页，提取剧情简介等信息。

    豆瓣简介有两种状态：
    - 折叠状态：<span property="v:summary"> 简短版；
    - 展开状态：<span class="all hidden"> 完整版。

    Args:
        html: 详情页 HTML。

    Returns:
        包含 summary 字段的字典；解析不到时 summary 为空字符串。
    """
    result = {"summary": ""}
    if not html:
        return result

    soup = BeautifulSoup(html, "html.parser")

    # 优先取完整版简介，其次折叠版。
    # 注意：PC 详情页的容器 id 实际是 link-report_intra（下划线），
    # 历史上也出现过 link-report-intra（连字符），两种都保留；
    # 移动端页面（m.douban.com）的简介在 .subject-intro .bd 下。
    for selector in (
        '#link-report_intra span.all.hidden',
        '#link-report-intra span.all.hidden',
        'span.all.hidden',
        '#link-report_intra [property="v:summary"]',
        '#link-report-intra [property="v:summary"]',
        '[property="v:summary"]',
        '#link-report_intra .short',
        '#link-report-intra .short',
        '#link-report .short',
        '.related-info .indent',
        '.subject-intro .bd',
        '#link-report_intra',
        '#link-report-intra',
    ):
        node = soup.select_one(selector)
        if node is None:
            continue
        text = node.get_text("\n", strip=True)
        text = _clean_summary(text)
        if text:
            result["summary"] = text
            break

    return result


def _clean_summary(text: str) -> str:
    """清洗简介文本：去掉多余空白与省略号占位。"""
    lines = [line.strip() for line in text.splitlines()]
    lines = [line for line in lines if line and line not in ("...", "…")]
    cleaned = "\n".join(lines).strip()
    for marker in ("(展开全部)", "（展开全部）"):
        if cleaned.endswith(marker):
            cleaned = cleaned[: -len(marker)].strip()
    return cleaned