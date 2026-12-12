"""电影数据模型。

仅供学习演示；抓取字段随网页结构变化，结果不稳定。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from PySide6.QtGui import QPixmap


@dataclass
class Movie:
    """单部电影的展示 / 抓取数据。"""

    title: str
    score: str = "暂无评分"
    poster_url: str = ""
    detail_url: str = ""
    description: str = ""
    # UI 层缓存的海报像素，不参与网络序列化
    poster_pixmap: Optional[QPixmap] = field(default=None, repr=False, compare=False)
