"""LangGraph 热映抓取流程的共享状态。"""

from __future__ import annotations

from typing import Any, Optional, TypedDict


class GraphState(TypedDict, total=False):
    """城市 + 搜索词 → 请求 → 重试 → LLM 提取。"""

    city: str
    keyword: str
    url: str

    # 网页与请求状态
    html: str
    status: str  # success | anti_bot | timeout | network_error | llm_error | done
    error: Optional[str]
    retry_count: int

    # LLM 结构化结果（dict 列表，再转 Movie）
    movies: list[dict[str, Any]]
