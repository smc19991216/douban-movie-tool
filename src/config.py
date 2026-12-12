"""全局配置：网络参数、城市列表、占位文案等常量。

所有可调参数集中在此，便于统一修改。
"""

from __future__ import annotations

import random

# ---------------------------------------------------------------------------
# 应用信息
# ---------------------------------------------------------------------------
APP_NAME = "豆瓣热映电影"
APP_VERSION = "1.0.0"

# ---------------------------------------------------------------------------
# 网络配置
# ---------------------------------------------------------------------------
# 单次请求超时时间（秒）
REQUEST_TIMEOUT = 12
# 请求间隔区间（秒），模拟正常用户浏览节奏，避免高频请求
DELAY_RANGE = (0.8, 2.0)
# 失败后的最大重试次数（不含首次请求）
MAX_RETRIES = 1
# 重试前的等待时间（秒）
RETRY_WAIT = 2.0
# 海报下载超时时间（秒）
IMAGE_TIMEOUT = 15
# 海报同时下载的最大并发数（避免一次性开启大量线程）
POSTER_MAX_CONCURRENT = 4
# 海报下载失败后的重试次数（不含首次）
IMAGE_MAX_RETRIES = 2
# 海报重试的递增等待基数（秒）：第 n 次重试等待 n * 该值
IMAGE_RETRY_WAIT = 1.0
# 详情页请求超时时间（秒）
DETAIL_TIMEOUT = 15

# 豆瓣根域名
DOUBAN_MOVIE_BASE = "https://movie.douban.com"

# 浏览器 User-Agent 池：每次请求随机挑选一个，模拟真实浏览器
USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36 Edg/130.0.0.0",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:133.0) Gecko/20100101 Firefox/133.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
]


def random_user_agent() -> str:
    """随机返回一个浏览器 User-Agent。"""
    return random.choice(USER_AGENTS)


# 移动端站点（m.douban.com）需要移动端 UA，否则会被反爬拦截页拦截
MOBILE_USER_AGENT = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 "
    "(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"
)


# ---------------------------------------------------------------------------
# 城市配置
# ---------------------------------------------------------------------------
# 默认城市
DEFAULT_CITY = "北京"

# 城市名 -> 豆瓣城市站点 slug（用于拼热映页 URL）
CITY_SLUGS: dict[str, str] = {
    "北京": "beijing",
    "上海": "shanghai",
    "广州": "guangzhou",
    "深圳": "shenzhen",
    "杭州": "hangzhou",
    "成都": "chengdu",
    "武汉": "wuhan",
    "南京": "nanjing",
    "重庆": "chongqing",
    "西安": "xian",
}

# 下拉框中的城市顺序
CITY_LIST: list[str] = list(CITY_SLUGS)


# ---------------------------------------------------------------------------
# 界面占位文案
# ---------------------------------------------------------------------------
TEXT_NO_POSTER = "暂无海报"
TEXT_NO_RATING = "暂无评分"
TEXT_NO_SUMMARY = "暂无剧情简介"
TEXT_LOADING_POSTER = "海报加载中…"
TEXT_LOADING_SUMMARY = "正在加载剧情简介…"