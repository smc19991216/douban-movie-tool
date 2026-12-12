"""LLM 结构化提取：把热映页 HTML 解析为电影列表。

使用 langchain-openai（兼容 DeepSeek / OpenAI 官方接口）。
"""

from __future__ import annotations

import logging
import re
from typing import Optional

from bs4 import BeautifulSoup
from langchain_openai import ChatOpenAI
from pydantic import BaseModel, Field

from config import (
    LLM_API_KEY,
    LLM_BASE_URL,
    LLM_HTML_MAX_CHARS,
    LLM_MODEL,
    PLACEHOLDER_SCORE,
    PLACEHOLDER_TITLE,
)

logger = logging.getLogger(__name__)


class MovieItem(BaseModel):
    """单部电影结构化字段。"""

    title: str = Field(description="电影中文名或展示名")
    score: str = Field(default=PLACEHOLDER_SCORE, description="评分，如 8.5；没有则写 暂无评分")
    poster_url: str = Field(default="", description="海报图片 URL，没有则空字符串")
    detail_url: str = Field(default="", description="详情页 URL，没有则空字符串")
    description: str = Field(default="", description="简介，列表页没有可留空")


class MovieListResult(BaseModel):
    movies: list[MovieItem] = Field(default_factory=list, description="热映电影列表")


def _build_llm() -> ChatOpenAI:
    if not LLM_API_KEY:
        raise RuntimeError(
            "未配置 LLM API Key。请设置环境变量 DEEPSEEK_API_KEY / OPENAI_API_KEY / LLM_API_KEY。"
        )
    kwargs: dict = {
        "model": LLM_MODEL,
        "api_key": LLM_API_KEY,
        "temperature": 0,
        "timeout": 90,
    }
    if LLM_BASE_URL:
        kwargs["base_url"] = LLM_BASE_URL
    return ChatOpenAI(**kwargs)


def prepare_html_for_llm(html: str) -> str:
    """用 bs4 去掉脚本样式等噪声，截断后送给 LLM。"""
    soup = BeautifulSoup(html or "", "html.parser")
    for tag in soup(["script", "style", "noscript", "svg", "iframe"]):
        tag.decompose()

    # 优先截取热映列表区域，缩小上下文
    focus = (
        soup.select_one("#nowplaying")
        or soup.select_one(".lists")
        or soup.select_one("#content")
        or soup.body
        or soup
    )
    text = focus.get_text("\n", strip=True) if focus else ""
    # 同时保留含 subject / 图片的简单属性片段，便于提取 URL
    links = []
    for a in (focus or soup).select("a[href*='/subject/']")[:80]:
        href = a.get("href") or ""
        title = a.get_text(strip=True)
        links.append(f"LINK\t{title}\t{href}")
    imgs = []
    for img in (focus or soup).select("img[src]")[:80]:
        src = img.get("src") or img.get("data-src") or ""
        alt = img.get("alt") or ""
        if src:
            imgs.append(f"IMG\t{alt}\t{src}")

    payload = "\n".join(
        [
            "=== TEXT ===",
            text,
            "=== LINKS ===",
            "\n".join(links),
            "=== IMAGES ===",
            "\n".join(imgs),
        ]
    )
    payload = re.sub(r"\n{3,}", "\n\n", payload).strip()
    if len(payload) > LLM_HTML_MAX_CHARS:
        payload = payload[:LLM_HTML_MAX_CHARS] + "\n…(已截断)"
    return payload


def extract_movies_with_llm(
    html: str, *, city: str, keyword: str
) -> tuple[list[dict], Optional[str]]:
    """调用 LLM 结构化提取。

    Returns:
        (movie_dicts, error_message)
    """
    try:
        content = prepare_html_for_llm(html)
        if not content.strip():
            return [], "【LLM解析失败】网页正文为空，无法提取电影列表。"

        llm = _build_llm()
        structured = llm.with_structured_output(MovieListResult)

        prompt = (
            "你是电影信息抽取助手。下面是豆瓣「正在热映」相关页面清洗后的文本。"
            f"城市：{city}。请提取正在热映的电影列表。\n"
            "每部电影需要：名称(title)、评分(score)、海报URL(poster_url)、"
            "详情URL(detail_url)、简介(description，没有可空)。\n"
            "评分缺失时填「暂无评分」；名称缺失的条目不要输出。\n"
            f"若用户搜索词非空（当前：{keyword!r}），只保留标题包含该词的影片；"
            "搜索词为空则返回全部。\n"
            "只根据给定内容提取，不要编造不存在的影片。\n\n"
            f"{content}"
        )

        result = structured.invoke(prompt)
        if result is None:
            return [], "【LLM解析失败】模型未返回结构化结果。"

        movies: list[dict] = []
        for item in result.movies:
            title = (item.title or "").strip()
            if not title or title in ("未知", "未知影片"):
                title = PLACEHOLDER_TITLE
            if title == PLACEHOLDER_TITLE:
                continue
            score = (item.score or "").strip() or PLACEHOLDER_SCORE
            if score in ("0", "0.0"):
                score = PLACEHOLDER_SCORE
            desc = (item.description or "").strip()
            movies.append(
                {
                    "title": title,
                    "score": score,
                    "poster_url": (item.poster_url or "").strip(),
                    "detail_url": (item.detail_url or "").strip(),
                    "description": desc,
                }
            )
        return movies, None

    except Exception as exc:  # noqa: BLE001
        logger.exception("LLM 结构化提取失败")
        return [], f"【LLM解析失败】{exc}"
