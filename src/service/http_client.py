"""HTTP 单次请求工具。

供 LangGraph「请求网页」节点使用：一次请求、分类状态，
重试次数由图编排，不在本模块内循环重试。
"""

from __future__ import annotations

import logging
import random
import time
from typing import Optional

import requests

from config import DELAY_RANGE, REQUEST_TIMEOUT

logger = logging.getLogger(__name__)

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:133.0) Gecko/20100101 Firefox/133.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 "
    "(KHTML, like Gecko) Version/18.1 Safari/605.1.15",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36 Edg/131.0.0.0",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36",
]

ANTI_BOT_MARKERS = (
    "检测到有异常请求",
    "请先登录",
    "验证码",
    "sec.douban.com",
    "captcha",
    "robot check",
    "异常请求从该ip",
)

# 图节点使用的状态码
STATUS_SUCCESS = "success"
STATUS_ANTI_BOT = "anti_bot"
STATUS_TIMEOUT = "timeout"
STATUS_NETWORK = "network_error"


def _new_session(referer: str = "https://movie.douban.com/") -> requests.Session:
    session = requests.Session()
    session.headers.update(
        {
            "User-Agent": random.choice(USER_AGENTS),
            "Accept": (
                "text/html,application/xhtml+xml,application/xml;"
                "q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8"
            ),
            "Accept-Language": "zh-CN,zh;q=0.9,en-US;q=0.8,en;q=0.7",
            "Accept-Encoding": "gzip, deflate",
            "Connection": "keep-alive",
            "Upgrade-Insecure-Requests": "1",
            "Cache-Control": "max-age=0",
            "Referer": referer or "https://movie.douban.com/",
            "Sec-Fetch-Dest": "document",
            "Sec-Fetch-Mode": "navigate",
            "Sec-Fetch-Site": "same-origin",
            "Sec-Fetch-User": "?1",
        }
    )
    return session


def detect_anti_bot_page(html: str) -> bool:
    if not html:
        return False
    sample = html[:8000].lower()
    return any(m.lower() in sample for m in ANTI_BOT_MARKERS)


def fetch_page_once(
    url: str,
    *,
    referer: str = "https://movie.douban.com/",
    as_bytes: bool = False,
) -> tuple[Optional[str | bytes], str, Optional[str]]:
    """发起一次带随机延时的请求。

    Returns:
        (body, status, error_message)
        status ∈ {success, anti_bot, timeout, network_error}
    """
    time.sleep(random.uniform(*DELAY_RANGE))
    session = _new_session(referer=referer)

    try:
        resp = session.get(url, timeout=REQUEST_TIMEOUT)

        if resp.status_code in (403, 429, 418, 503):
            msg = (
                f"【反爬拦截】访问被拒绝或限流（HTTP {resp.status_code}）。\n"
                "豆瓣可能触发了反爬机制，请稍后再试或改用演示数据。"
            )
            return None, STATUS_ANTI_BOT, msg

        if resp.status_code != 200:
            msg = (
                f"【网络错误】服务器返回异常状态码 HTTP {resp.status_code}。\n"
                f"地址：{url}"
            )
            return None, STATUS_NETWORK, msg

        if as_bytes:
            return resp.content, STATUS_SUCCESS, None

        resp.encoding = resp.apparent_encoding or "utf-8"
        html = resp.text
        if detect_anti_bot_page(html):
            msg = (
                "【反爬拦截】页面返回了验证码或异常访问提示，而非正常内容。\n"
                "请稍后再试，或将 USE_DEMO_DATA 设为 True。"
            )
            return None, STATUS_ANTI_BOT, msg

        return html, STATUS_SUCCESS, None

    except requests.Timeout:
        msg = (
            f"【网络错误】请求超时（{REQUEST_TIMEOUT} 秒）。\n"
            "请检查网络是否畅通，或稍后再试。"
        )
        return None, STATUS_TIMEOUT, msg
    except requests.ConnectionError as exc:
        msg = (
            f"【网络错误】无法连接服务器：{exc}\n"
            "请检查本机网络、代理或 DNS 设置。"
        )
        return None, STATUS_NETWORK, msg
    except requests.RequestException as exc:
        msg = f"【网络错误】请求失败：{exc}"
        return None, STATUS_NETWORK, msg
    finally:
        session.close()
