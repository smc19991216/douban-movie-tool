"""电影数据服务门面。

- USE_DEMO_DATA=True：返回演示数据，不走 LangGraph / 网络 / LLM
- USE_DEMO_DATA=False：热映列表交给 LangGraph 编排
- 详情 / 海报仍走 HTTP（子线程调用，不阻塞 UI）
"""

from __future__ import annotations

import logging
import re
from typing import Optional
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from config import (
    PLACEHOLDER_SCORE,
    PLACEHOLDER_SUMMARY,
    PLACEHOLDER_TITLE,
    USE_DEMO_DATA,
)
from models import Movie
from service.http_client import STATUS_SUCCESS, fetch_page_once
from service.movie_urls import CITY_SLUGS

logger = logging.getLogger(__name__)

DEMO_MOVIES = [
    Movie(
        title="示例电影 · 星际漫游",
        score="8.6",
        detail_url="demo://1",
        description="这是一条演示简介，用于验证详情弹窗布局。",
    ),
    Movie(
        title="示例电影 · 雨夜回廊",
        score="7.9",
        detail_url="demo://2",
        description="另一条演示简介。点击卡片即可打开详情窗口。",
    ),
    Movie(
        title="示例电影 · 春日邮局",
        score=PLACEHOLDER_SCORE,
        detail_url="demo://3",
        description="",
    ),
    Movie(
        title="示例电影 · 北方的灯",
        score="9.1",
        detail_url="demo://4",
        description="用于检查多列卡片网格与详情页滚动简介区域的展示效果。",
    ),
    Movie(
        title="示例电影 · 码头黄昏",
        score="8.2",
        detail_url="demo://5",
        description="演示数据可按关键词过滤，方便联调搜索框与城市切换流程。",
    ),
]


def _safe_title(raw: str) -> str:
    text = (raw or "").strip()
    if not text or text in ("未知", "未知影片", "无标题"):
        return PLACEHOLDER_TITLE
    return text


def _safe_score(raw: str) -> str:
    text = (raw or "").strip()
    if not text or text in ("0", "0.0", "未知", "未知影片"):
        return PLACEHOLDER_SCORE
    return text


def _safe_summary(raw: str) -> str:
    text = (raw or "").strip()
    return text if text else PLACEHOLDER_SUMMARY


class MovieService:
    """供 QThread 调用的服务门面；不在主线程执行。"""

    DEFAULT_CITIES = list(CITY_SLUGS.keys())

    def fetch_hot_movies(
        self, city_name: str, keyword: str = ""
    ) -> tuple[list[Movie], Optional[str]]:
        """热映列表：演示数据 或 LangGraph。"""
        try:
            if USE_DEMO_DATA:
                return self._demo_hot_movies(keyword), None

            from graph.workflow import run_hot_movies_graph

            return run_hot_movies_graph(city_name, keyword)
        except Exception as exc:  # noqa: BLE001
            logger.exception("fetch_hot_movies 失败")
            return [], f"【网络错误】加载热映失败：{exc}"

    def fetch_movie_detail(
        self, detail_url: str
    ) -> tuple[Optional[Movie], Optional[str]]:
        """详情页（演示或单次 HTTP + bs4；不走整图）。"""
        try:
            url = (detail_url or "").strip()
            if not url:
                return None, "【LLM解析失败】缺少电影详情链接"

            if USE_DEMO_DATA:
                return self._demo_movie_detail(url)

            body, status, err = fetch_page_once(url)
            if status != STATUS_SUCCESS or not isinstance(body, str):
                return None, err or "【网络错误】详情页请求失败"

            try:
                return self._parse_detail(body, url), None
            except Exception as exc:  # noqa: BLE001
                logger.exception("解析详情失败")
                return None, f"【LLM解析失败】详情解析异常：{exc}"
        except Exception as exc:  # noqa: BLE001
            logger.exception("fetch_movie_detail 失败")
            return None, f"【网络错误】加载详情失败：{exc}"

    def fetch_poster_bytes(
        self, poster_url: str
    ) -> tuple[Optional[bytes], Optional[str]]:
        try:
            if USE_DEMO_DATA:
                return None, "演示模式无海报"
            url = (poster_url or "").strip()
            if not url:
                return None, "【网络错误】缺少海报地址"
            body, status, err = fetch_page_once(
                url, referer="https://movie.douban.com/", as_bytes=True
            )
            if status != STATUS_SUCCESS or not isinstance(body, (bytes, bytearray)):
                return None, err or "【网络错误】海报下载失败"
            return bytes(body), None
        except Exception as exc:  # noqa: BLE001
            logger.exception("fetch_poster_bytes 失败")
            return None, f"【网络错误】下载海报失败：{exc}"

    @staticmethod
    def _demo_hot_movies(keyword: str) -> list[Movie]:
        keyword = (keyword or "").strip().lower()
        movies = list(DEMO_MOVIES)
        if keyword:
            movies = [m for m in movies if keyword in m.title.lower()]
        return movies

    @staticmethod
    def _demo_movie_detail(detail_url: str) -> tuple[Optional[Movie], Optional[str]]:
        for movie in DEMO_MOVIES:
            if movie.detail_url == detail_url:
                return movie, None
        return None, f"【LLM解析失败】未找到电影：{detail_url}"

    def _parse_detail(self, html: str, detail_url: str) -> Movie:
        soup = BeautifulSoup(html, "html.parser")

        title = ""
        title_el = soup.select_one('span[property="v:itemreviewed"], #content h1 span')
        if title_el:
            title = title_el.get_text(strip=True)
        if not title:
            og = soup.select_one('meta[property="og:title"]')
            title = (og.get("content") or "").strip() if og else ""

        score = PLACEHOLDER_SCORE
        score_el = soup.select_one("strong.ll.rating_num, strong[property='v:average']")
        if score_el:
            score = _safe_score(score_el.get_text(strip=True))

        poster_url = ""
        poster_el = soup.select_one("div#mainpic img, a.nbgnbg img, img[rel='v:image']")
        if poster_el:
            poster_url = (poster_el.get("src") or "").strip()
        if not poster_url:
            og_img = soup.select_one('meta[property="og:image"]')
            if og_img:
                poster_url = (og_img.get("content") or "").strip()

        description = _safe_summary(self._extract_summary(soup))

        return Movie(
            title=_safe_title(title),
            score=score,
            poster_url=poster_url,
            detail_url=detail_url,
            description=description,
        )

    @staticmethod
    def _extract_summary(soup: BeautifulSoup) -> str:
        for selector in (
            "#link-report-intra span.all",
            "#link-report span.all",
            'span[property="v:summary"]',
            "#link-report-intra",
            "#link-report",
        ):
            el = soup.select_one(selector)
            if not el:
                continue
            text = el.get_text("\n", strip=True)
            text = re.sub(r"\s*©豆瓣.*$", "", text, flags=re.S)
            text = re.sub(r"^(?:\s*剧情简介\s*)", "", text)
            if text:
                return text
        return ""
