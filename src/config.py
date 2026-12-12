"""全局配置。

切换 USE_DEMO_DATA 即可在演示数据与真实抓取（LangGraph）之间切换。
打包后的 exe 同样读取此开关（改完后需重新打包才生效）。
API Key 优先读环境变量，避免把密钥写进仓库。
"""

from __future__ import annotations

import os

# True：使用内置演示数据，不走 LangGraph / 网络 / LLM（联调 UI）
# False：走 LangGraph 编排（请求 → 重试 → LLM 结构化提取）
USE_DEMO_DATA = True

# HTTP：单次超时；图内最多再重试 MAX_RETRIES 次（合计 MAX_RETRIES+1 次尝试）
REQUEST_TIMEOUT = 15
MAX_RETRIES = 2

# 请求前随机延时区间（秒）：1～3 秒
DELAY_RANGE = (1.0, 3.0)

# 列表页卡片网格列数
CARD_COLUMNS = 4

# 解析字段缺失时的友好占位
PLACEHOLDER_TITLE = "暂无片名"
PLACEHOLDER_SCORE = "暂无评分"
PLACEHOLDER_SUMMARY = "暂无简介"

# ---------------------------------------------------------------------------
# LLM（OpenAI 兼容：官方 OpenAI 或 DeepSeek）
# ---------------------------------------------------------------------------

# "deepseek" | "openai"
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "deepseek").strip().lower()

# DeepSeek：https://api.deepseek.com ；OpenAI：可留空用官方默认
LLM_BASE_URL = os.getenv(
    "LLM_BASE_URL",
    "https://api.deepseek.com" if LLM_PROVIDER == "deepseek" else "",
).strip()

LLM_MODEL = os.getenv(
    "LLM_MODEL",
    "deepseek-chat" if LLM_PROVIDER == "deepseek" else "gpt-4o-mini",
).strip()

# 优先 DEEPSEEK_API_KEY / OPENAI_API_KEY，其次通用 LLM_API_KEY
LLM_API_KEY = (
    os.getenv("DEEPSEEK_API_KEY")
    or os.getenv("OPENAI_API_KEY")
    or os.getenv("LLM_API_KEY")
    or ""
).strip()

# 送给 LLM 的 HTML 文本上限（字符），避免超上下文
LLM_HTML_MAX_CHARS = 28000
