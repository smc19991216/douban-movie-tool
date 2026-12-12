"""豆瓣热映电影工具 — 程序入口。

启动方式（在项目根目录）:
    python src/main.py

业务分层：
    config          USE_DEMO_DATA / 超时 / LLM 配置
    graph           LangGraph：请求 → 重试 → LLM 提取
    service         门面（演示 or 调 graph）
    thread          QThread，避免卡 UI
    ui              主窗口与卡片展示
    paths           开发 / PyInstaller 资源路径
"""

from __future__ import annotations

import logging
import sys
from pathlib import Path


def _bootstrap_sys_path() -> None:
    """开发与 PyInstaller 打包环境下，保证可 import config / ui / service。"""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        root = str(sys._MEIPASS)  # type: ignore[attr-defined]
    else:
        root = str(Path(__file__).resolve().parent)
    if root not in sys.path:
        sys.path.insert(0, root)


_bootstrap_sys_path()

from PySide6.QtWidgets import QApplication  # noqa: E402

from ui.main_window import MainWindow  # noqa: E402


def main() -> int:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )

    app = QApplication(sys.argv)
    app.setApplicationName("豆瓣热映电影工具")
    app.setStyle("Fusion")

    # 未捕获异常也弹窗提示，避免静默闪退
    def _excepthook(exc_type, exc, tb):
        logging.exception("未捕获异常", exc_info=(exc_type, exc, tb))
        try:
            from PySide6.QtWidgets import QMessageBox

            QMessageBox.critical(
                None,
                "程序异常",
                f"发生未预期错误，程序将继续尝试运行：\n{exc_type.__name__}: {exc}",
            )
        except Exception:  # noqa: BLE001
            pass

    sys.excepthook = _excepthook

    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
