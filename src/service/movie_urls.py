"""城市与热映页 URL 映射。"""

from __future__ import annotations

from typing import Optional

CITY_SLUGS = {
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

NOWPLAYING_URL = "https://movie.douban.com/cinema/nowplaying/{slug}/"


def build_nowplaying_url(city_name: str) -> tuple[str, Optional[str]]:
    slug = CITY_SLUGS.get((city_name or "").strip())
    if not slug:
        return "", f"【网络错误】暂不支持的城市：{city_name}"
    return NOWPLAYING_URL.format(slug=slug), None
