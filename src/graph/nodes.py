"""LangGraph 节点：请求网页 / 重试 / LLM 提取 / 失败收口。"""

from __future__ import annotations

import logging
from typing import Literal

from config import MAX_RETRIES
from graph.state import GraphState
from service.http_client import (
    STATUS_ANTI_BOT,
    STATUS_NETWORK,
    STATUS_SUCCESS,
    STATUS_TIMEOUT,
    fetch_page_once,
)
from service.movie_urls import build_nowplaying_url

logger = logging.getLogger(__name__)


def prepare_params(state: GraphState) -> GraphState:
    """接收城市 + 搜索词，拼好热映页 URL。"""
    city = (state.get("city") or "").strip()
    keyword = (state.get("keyword") or "").strip()
    url, err = build_nowplaying_url(city)
    if err:
        return {
            **state,
            "city": city,
            "keyword": keyword,
            "url": "",
            "status": "network_error",
            "error": err,
            "retry_count": int(state.get("retry_count") or 0),
            "movies": [],
        }
    return {
        **state,
        "city": city,
        "keyword": keyword,
        "url": url,
        "status": "",
        "error": None,
        "retry_count": int(state.get("retry_count") or 0),
        "movies": [],
        "html": "",
    }


def fetch_page(state: GraphState) -> GraphState:
    """请求网页节点（单次；重试由图边负责）。"""
    url = state.get("url") or ""
    if not url:
        return {
            **state,
            "status": STATUS_NETWORK,
            "error": state.get("error")
            or "【网络错误】缺少热映页地址。",
        }

    logger.info(
        "fetch_page city=%s retry=%s url=%s",
        state.get("city"),
        state.get("retry_count"),
        url,
    )
    body, status, err = fetch_page_once(url)
    if status != STATUS_SUCCESS:
        return {
            **state,
            "html": "",
            "status": status,
            "error": err,
        }
    return {
        **state,
        "html": body if isinstance(body, str) else "",
        "status": STATUS_SUCCESS,
        "error": None,
    }


def bump_retry(state: GraphState) -> GraphState:
    """重试节点：计数 +1，回到请求节点。"""
    count = int(state.get("retry_count") or 0) + 1
    logger.info("bump_retry -> %s / %s", count, MAX_RETRIES)
    return {
        **state,
        "retry_count": count,
        "html": "",
    }


def llm_extract(state: GraphState) -> GraphState:
    """成功分支：LLM 结构化提取电影列表。"""
    from graph.llm_extract import extract_movies_with_llm

    html = state.get("html") or ""
    city = state.get("city") or ""
    keyword = state.get("keyword") or ""
    movies, err = extract_movies_with_llm(html, city=city, keyword=keyword)
    if err:
        return {
            **state,
            "status": "llm_error",
            "error": err,
            "movies": [],
        }
    return {
        **state,
        "status": "done",
        "error": None,
        "movies": movies,
    }


def finalize_failure(state: GraphState) -> GraphState:
    """重试用尽或不可恢复失败时收口。"""
    status = state.get("status") or STATUS_NETWORK
    err = state.get("error") or "【网络错误】抓取失败。"
    # 附注重试信息，便于 UI 展示
    retry = int(state.get("retry_count") or 0)
    if retry >= MAX_RETRIES and "已自动重试" not in err:
        err = f"{err}\n（已自动重试 {MAX_RETRIES} 次）"
    return {
        **state,
        "status": status,
        "error": err,
        "movies": [],
    }


def route_after_fetch(
    state: GraphState,
) -> Literal["llm_extract", "bump_retry", "finalize_failure"]:
    """分支：成功 → LLM；403/超时等可重试 → 重试节点；否则失败收口。"""
    status = state.get("status") or ""
    if status == STATUS_SUCCESS:
        return "llm_extract"

    # 准备参数阶段就失败（如非法城市）直接结束
    if not state.get("url"):
        return "finalize_failure"

    retry = int(state.get("retry_count") or 0)
    retriable = status in (STATUS_ANTI_BOT, STATUS_TIMEOUT, STATUS_NETWORK)
    if retriable and retry < MAX_RETRIES:
        return "bump_retry"
    return "finalize_failure"
