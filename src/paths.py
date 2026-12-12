"""资源与运行路径工具。

开发时以 src/ 为基准；PyInstaller 打包后以 sys._MEIPASS（临时解压目录）
或可执行文件所在目录为准，避免 exe 启动后找不到模块/资源。
"""

from __future__ import annotations

import sys
from pathlib import Path


def is_frozen() -> bool:
    """是否处于 PyInstaller 等打包运行环境。"""
    return bool(getattr(sys, "frozen", False))


def app_dir() -> Path:
    """应用程序根目录。

    - 开发：src/ 目录
    - 打包 onefile：可执行文件所在目录
    """
    if is_frozen():
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


def bundle_dir() -> Path:
    """打包资源解压目录（开发时等同 app_dir）。

    onefile 模式下数据文件在 sys._MEIPASS。
    """
    if is_frozen() and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)  # type: ignore[attr-defined]
    return app_dir()


def resource_path(*parts: str) -> Path:
    """拼接打包内资源路径，例如 resource_path('assets', 'icon.ico')。"""
    return bundle_dir().joinpath(*parts)


def ensure_src_on_path() -> None:
    """保证 src（或打包内同级模块）在 sys.path 中，统一 import 方式。"""
    root = str(bundle_dir())
    if root not in sys.path:
        sys.path.insert(0, root)
