"""路径工具：兼容源码运行与 PyInstaller 打包运行。"""

from __future__ import annotations

import sys
from pathlib import Path


def is_frozen() -> bool:
    """当前是否运行在 PyInstaller 打包后的 exe 中。"""
    return getattr(sys, "frozen", False)


def app_root() -> Path:
    """应用根目录。

    - 源码运行：项目根目录（src 的上一级）。
    - 打包运行：exe 所在目录。
    """
    if is_frozen():
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def resource_path(relative: str) -> Path:
    """获取只读资源路径（打包后位于 _MEIPASS 临时目录）。"""
    if hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS) / relative
    return app_root() / relative


def poster_cache_dir() -> Path:
    """海报缓存目录（可写），首次使用时自动创建。"""
    cache_dir = app_root() / ".cache" / "posters"
    cache_dir.mkdir(parents=True, exist_ok=True)
    return cache_dir


def city_cache_file() -> Path:
    """城市列表本地缓存文件（可写，用于访问受限时降级展示）。"""
    cache_dir = app_root() / ".cache"
    cache_dir.mkdir(parents=True, exist_ok=True)
    return cache_dir / "city_cache.json"