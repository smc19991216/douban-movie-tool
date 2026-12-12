"""应用入口。

用法：
    python src/main.py
"""

from __future__ import annotations

import logging
import sys
import traceback

from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import QApplication, QMessageBox

from config import APP_NAME
from ui.main_window import MainWindow


def _setup_logging() -> None:
    """配置日志：控制台输出，方便排查问题。"""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )


def _install_excepthook() -> None:
    """全局异常兜底：打印日志并友好弹窗，避免程序闪退。"""

    def _hook(exc_type, exc_value, exc_tb):
        message = "".join(traceback.format_exception(exc_type, exc_value, exc_tb))
        logging.getLogger("app").error("未捕获异常:\n%s", message)
        QMessageBox.critical(
            None,
            "程序出错",
            f"发生未预期的错误，程序将继续运行。\n\n{exc_value}",
        )

    sys.excepthook = _hook


def main() -> int:
    """启动应用。"""
    _setup_logging()
    _install_excepthook()

    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setFont(QFont("Microsoft YaHei UI", 10))

    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())