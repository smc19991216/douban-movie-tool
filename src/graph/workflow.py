"""热映电影 LangGraph 工作流。

流程：
    参数接收(城市+搜索词)
      → 请求网页
      → 分支(成功 / 403反爬 / 超时 / 网络错误)
          ├─ 成功 → LLM 结构化提取 → 结束
          └─ 失败 → 重试节点（最多 MAX_RETRIES 次）→ 再请求
                     用尽则失败收口 → 结束
"""

from __future__ import annotations

import logging
from typing import Optional

from langgraph.graph import END, START, StateGraph

from config import MAX_RETRIES, PLACEHOLDER_SCORE, PLACEHOLDER_TITLE
from graph.nodes import (
    bump_retry,
    fetch_page,
    finalize_failure,
    llm_extract,
    prepare_params,
    route_after_fetch,
)
from graph.state import GraphState
from models import Movie

logger = logging.getLogger(__name__)

_compiled = None


def build_hot_movies_graph():
    """编译热映抓取图（惰性单例）。"""
    global _compiled
    if _compiled is not None:
        return _compiled

    g = StateGraph(GraphState)
    g.add_node("prepare_params", prepare_params)
    g.add_node("fetch_page", fetch_page)
    g.add_node("bump_retry", bump_retry)
    g.add_node("llm_extract", llm_extract)
    g.add_node("finalize_failure", finalize_failure)

    g.add_edge(START, "prepare_params")
    g.add_edge("prepare_params", "fetch_page")
    g.add_conditional_edges(
        "fetch_page",
        route_after_fetch,
        {
            "llm_extract": "llm_extract",
            "bump_retry": "bump_retry",
            "finalize_failure": "finalize_failure",
        },
    )
    g.add_edge("bump_retry", "fetch_page")
    g.add_edge("llm_extract", END)
    g.add_edge("finalize_failure", END)

    _compiled = g.compile()
    logger.info("hot movies graph compiled (max_retries=%s)", MAX_RETRIES)
    return _compiled


def _dicts_to_movies(items: list[dict]) -> list[Movie]:
    movies: list[Movie] = []
    for raw in items or []:
        title = (raw.get("title") or "").strip() or PLACEHOLDER_TITLE
        if title == PLACEHOLDER_TITLE:
            continue
        score = (raw.get("score") or "").strip() or PLACEHOLDER_SCORE
        movies.append(
            Movie(
                title=title,
                score=score,
                poster_url=(raw.get("poster_url") or "").strip(),
                detail_url=(raw.get("detail_url") or "").strip(),
                description=(raw.get("description") or "").strip(),
            )
        )
    return movies


def run_hot_movies_graph(
    city: str, keyword: str = ""
) -> tuple[list[Movie], Optional[str]]:
    """执行图并返回 (电影列表, 错误文案)。

    错误前缀约定：
        【反爬拦截】【网络错误】【LLM解析失败】
    """
    try:
        graph = build_hot_movies_graph()
        final: GraphState = graph.invoke(
            {
                "city": city,
                "keyword": keyword or "",
                "retry_count": 0,
                "movies": [],
                "html": "",
                "status": "",
                "error": None,
                "url": "",
            }
        )
    except Exception as exc:  # noqa: BLE001
        logger.exception("LangGraph 执行失败")
        return [], f"【网络错误】LangGraph 执行异常：{exc}"

    status = final.get("status") or ""
    err = final.get("error")

    if status == "done":
        return _dicts_to_movies(list(final.get("movies") or [])), None

    if status == "llm_error":
        return [], err or "【LLM解析失败】结构化提取失败。"

    return [], err or "【网络错误】抓取失败。"
