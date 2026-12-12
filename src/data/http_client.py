"""数据请求层 - HTTP 客户端。

职责：构造会话、设置请求头、控制请求间隔、分类异常。
本模块不解析业务数据，只负责「安全地拿到内容或可读的错误信息」。
"""

from __future__ import annotations

import logging
import random
import time
from dataclasses import dataclass

import requests

from config import (
    DELAY_RANGE,
    DOUBAN_MOVIE_BASE,
    MOBILE_USER_AGENT,
    REQUEST_TIMEOUT,
    random_user_agent,
)

logger = logging.getLogger(__name__)

# 触发反爬的常见状态码
_ANTI_BOT_STATUS = {403, 418, 429, 503}

# 页面中出现这些关键字，说明返回的是验证码 / 拦截页。
# 注意：「载入中」这种通用文案在正常页面也可能出现，不能作为拦截特征；
# 豆瓣的 PoW 拦截页是一个 POST 到 /c 的表单，带有 tok / cha / sol 字段。
_ANTI_BOT_MARKERS = (
    "检测到有异常请求",
    "请先登录",
    "验证码",
    "sec.douban.com",
    "captcha",
    "robot check",
    'id="sec" method="post"',
    'name="cha"',
    'name="tok"',
)


@dataclass
class HttpResult:
    """HTTP 请求结果。

    Attributes:
        content: 成功时的响应内容（文本或二进制），失败为 None。
        error:   面向用户的错误文案，成功为空字符串。
        status:  HTTP 状态码（可能为 0，表示请求未完成）。
    """

    content: str | bytes | None = None
    error: str = ""
    status: int = 0
    anti_bot: bool = False

    @property
    def ok(self) -> bool:
        return self.content is not None and not self.error


class HttpClient:
    """带反爬保护与异常分类的 HTTP 客户端。

    特性：
    - 每次请求前随机延时（DELAY_RANGE），避免高频访问；
    - 随机浏览器 User-Agent + 完整浏览器请求头；
    - 超时、连接错误、反爬拦截等异常统一转换为友好文案。
    """

    def __init__(self) -> None:
        self._session = requests.Session()

    # ------------------------------------------------------------------
    # 内部工具
    # ------------------------------------------------------------------
    def _headers(self, url: str, referer: str, extra: dict[str, str] | None = None) -> dict[str, str]:
        """构造模拟浏览器的请求头。

        Args:
            url:     请求地址（移动端站点使用移动端 UA）。
            referer: Referer 头。
            extra:   额外请求头（如图片请求需要的 Accept）。
        """
        ua = MOBILE_USER_AGENT if "m.douban.com" in url else random_user_agent()
        headers = {
            "User-Agent": ua,
            "Accept": (
                "text/html,application/xhtml+xml,application/xml;"
                "q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8"
            ),
            "Accept-Language": "zh-CN,zh;q=0.9,en-US;q=0.8,en;q=0.7",
            "Connection": "keep-alive",
            "Upgrade-Insecure-Requests": "1",
            "Referer": referer or DOUBAN_MOVIE_BASE + "/",
            "Sec-Fetch-Dest": "document",
            "Sec-Fetch-Mode": "navigate",
            "Sec-Fetch-Site": "same-origin",
        }
        if extra:
            headers.update(extra)
        return headers

    @staticmethod
    def _is_anti_bot(text: str) -> bool:
        """根据页面关键字判断是否被反爬拦截。"""
        sample = text[:8000].lower()
        return any(marker.lower() in sample for marker in _ANTI_BOT_MARKERS)

    @staticmethod
    def _polite_delay() -> None:
        """请求前随机延时，降低请求频率。"""
        time.sleep(random.uniform(*DELAY_RANGE))

    # ------------------------------------------------------------------
    # 对外接口
    # ------------------------------------------------------------------
    def get_text(
        self,
        url: str,
        *,
        referer: str = "",
        timeout: int = REQUEST_TIMEOUT,
    ) -> HttpResult:
        """获取网页文本（HTML）。

        Args:
            url:     请求地址。
            referer: Referer 头，默认豆瓣首页。
            timeout: 超时时间（秒）。

        Returns:
            HttpResult，成功时 content 为 HTML 文本。
        """
        return self._request(url, referer=referer, timeout=timeout, as_bytes=False)

    def get_json(
        self,
        url: str,
        *,
        params: dict[str, str] | None = None,
        referer: str = "",
        timeout: int = REQUEST_TIMEOUT,
    ) -> HttpResult:
        """获取 JSON 接口内容（如 subject_suggest），成功时 content 为解析后的对象。"""
        result = self._request(
            url,
            referer=referer,
            timeout=timeout,
            as_bytes=False,
            params=params,
            expect_json=True,
        )
        return result

    def get_bytes(
        self,
        url: str,
        *,
        referer: str = "",
        timeout: int = REQUEST_TIMEOUT,
        extra_headers: dict[str, str] | None = None,
        polite_delay: bool = True,
    ) -> HttpResult:
        """获取二进制内容（用于下载海报图片）。

        Args:
            url:           图片地址。
            referer:       Referer 头，默认豆瓣首页；防盗链要求必须带。
            timeout:       超时时间（秒）。
            extra_headers: 额外请求头（Accept / Sec-Fetch-Dest 等）。
            polite_delay:  是否在请求前随机延时。
        """
        return self._request(
            url,
            referer=referer,
            timeout=timeout,
            as_bytes=True,
            extra=extra_headers,
            polite_delay=polite_delay,
        )

    def close(self) -> None:
        """释放会话资源。"""
        self._session.close()

    # ------------------------------------------------------------------
    # 核心请求逻辑
    # ------------------------------------------------------------------
    def _request(
        self,
        url: str,
        *,
        referer: str,
        timeout: int,
        as_bytes: bool,
        extra: dict[str, str] | None = None,
        polite_delay: bool = True,
        params: dict[str, str] | None = None,
        expect_json: bool = False,
    ) -> HttpResult:
        """执行一次请求并分类处理所有异常。"""
        if polite_delay:
            self._polite_delay()
        logger.debug("GET %s", url)

        try:
            resp = self._session.get(
                url,
                params=params,
                headers=self._headers(url, referer, extra),
                timeout=timeout,
            )
        except requests.Timeout:
            return HttpResult(
                error=f"请求超时（{timeout} 秒），请检查网络后重试。"
            )
        except requests.ConnectionError:
            return HttpResult(
                error="无法连接服务器，请检查网络、代理或防火墙设置。"
            )
        except requests.RequestException as exc:  # 其它 requests 异常兜底
            logger.warning("请求异常: %s", exc)
            return HttpResult(error=f"网络请求失败：{exc}")

        # 反爬 / 限流
        if resp.status_code in _ANTI_BOT_STATUS:
            return HttpResult(
                error=(
                    f"豆瓣暂时限制了访问（HTTP {resp.status_code}），"
                    "可能触发了反爬机制，请稍后再试。"
                ),
                status=resp.status_code,
                anti_bot=True,
            )

        # 其它非 200
        if resp.status_code != 200:
            return HttpResult(
                error=f"服务器返回异常状态码 HTTP {resp.status_code}。",
                status=resp.status_code,
            )

        if as_bytes:
            return HttpResult(content=resp.content, status=resp.status_code)

        # 文本：优先使用页面声明的编码
        resp.encoding = resp.apparent_encoding or "utf-8"
        html = resp.text
        if self._is_anti_bot(html):
            return HttpResult(
                error="豆瓣返回了验证码或异常访问提示，请稍后再试。",
                status=resp.status_code,
                anti_bot=True,
            )
        if expect_json:
            try:
                return HttpResult(content=resp.json(), status=resp.status_code)
            except ValueError:
                return HttpResult(
                    error="接口返回内容不是合法 JSON，可能被拦截或接口已变更。",
                    status=resp.status_code,
                )
        return HttpResult(content=html, status=resp.status_code)