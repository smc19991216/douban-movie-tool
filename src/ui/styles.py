"""深色主题样式表（QSS）。

统一管理配色、圆角、间距，便于整体换肤。
"""

# 主题色板
COLORS = {
    "bg": "#0f1115",          # 窗口背景
    "surface": "#171a21",     # 卡片 / 面板
    "surface_hover": "#1e222b",
    "border": "#262b36",
    "text": "#e8eaed",
    "text_muted": "#8b93a1",
    "accent": "#21c55d",      # 豆瓣绿
    "accent_hover": "#1aad50",
    "warning": "#f59e0b",
    "danger": "#ef4444",
}

DARK_QSS = """
/* ---------- 全局 ---------- */
QWidget {
    background-color: #0f1115;
    color: #e8eaed;
    font-family: "Microsoft YaHei UI", "Microsoft YaHei", "Segoe UI", sans-serif;
    font-size: 13px;
}

QMainWindow, QDialog {
    background-color: #0f1115;
}

/* ---------- 顶部栏 ---------- */
#TopBar {
    background-color: #171a21;
    border-bottom: 1px solid #262b36;
}

#AppTitle {
    font-size: 17px;
    font-weight: 600;
    color: #e8eaed;
}

/* ---------- 输入框 ---------- */
QLineEdit {
    background-color: #1e222b;
    border: 1px solid #2c3240;
    border-radius: 10px;
    padding: 8px 12px;
    selection-background-color: #21c55d;
    selection-color: #0f1115;
}
QLineEdit:focus {
    border: 1px solid #21c55d;
}
QLineEdit::placeholder {
    color: #6b7280;
}

/* ---------- 下拉框 ---------- */
QComboBox {
    background-color: #1e222b;
    border: 1px solid #2c3240;
    border-radius: 10px;
    padding: 8px 12px;
    min-width: 100px;
}
QComboBox:hover {
    border: 1px solid #3a4150;
}
QComboBox::drop-down {
    border: none;
    width: 24px;
}
QComboBox QAbstractItemView {
    background-color: #1e222b;
    border: 1px solid #2c3240;
    border-radius: 8px;
    padding: 4px;
    selection-background-color: #21c55d;
    selection-color: #0f1115;
    outline: none;
}

/* ---------- 按钮 ---------- */
QPushButton {
    background-color: #21c55d;
    color: #0f1115;
    border: none;
    border-radius: 10px;
    padding: 8px 16px;
    font-weight: 600;
}
QPushButton:hover {
    background-color: #1aad50;
}
QPushButton:pressed {
    background-color: #16964a;
}
QPushButton#GhostButton {
    background-color: transparent;
    color: #8b93a1;
    border: 1px solid #2c3240;
}
QPushButton#GhostButton:hover {
    color: #e8eaed;
    border: 1px solid #3a4150;
}

/* ---------- 滚动区域 ---------- */
QScrollArea {
    border: none;
    background: transparent;
}
QScrollArea > QWidget > QWidget {
    background: transparent;
}

QScrollBar:vertical {
    background: transparent;
    width: 10px;
    margin: 0;
}
QScrollBar::handle:vertical {
    background: #2c3240;
    border-radius: 5px;
    min-height: 30px;
}
QScrollBar::handle:vertical:hover {
    background: #3a4150;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0;
}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
    background: none;
}

/* ---------- 电影卡片 ---------- */
#MovieCard {
    background-color: #171a21;
    border: 1px solid #262b36;
    border-radius: 14px;
}
#MovieCard:hover {
    background-color: #1e222b;
    border: 1px solid #3a4150;
}
#CardPoster {
    background-color: #1e222b;
    border-radius: 10px;
    color: #6b7280;
    font-size: 12px;
}
#CardTitle {
    font-size: 13px;
    font-weight: 600;
    color: #e8eaed;
}
#CardRating {
    color: #f5b942;
    font-size: 13px;
    font-weight: 600;
}
#CardRatingEmpty {
    color: #6b7280;
    font-size: 12px;
}

/* ---------- 加载动画 ---------- */
#LoadingBar {
    background-color: #1e222b;
    border: none;
    border-radius: 3px;
}
#LoadingBar::chunk {
    background-color: #21c55d;
    border-radius: 3px;
}
#LoadingHint {
    color: #8b93a1;
    font-size: 13px;
}

/* ---------- 提示页 ---------- */
#MessageIcon {
    font-size: 40px;
}
#MessageTitle {
    font-size: 16px;
    font-weight: 600;
    color: #e8eaed;
}
#MessageDetail {
    color: #8b93a1;
    font-size: 13px;
    line-height: 1.6;
}

/* ---------- 详情弹窗 ---------- */
#DetailDialog {
    background-color: #171a21;
}
#DetailPoster {
    background-color: #1e222b;
    border-radius: 12px;
    color: #6b7280;
}
#DetailTitle {
    font-size: 22px;
    font-weight: 700;
    color: #e8eaed;
}
#DetailRating {
    color: #f5b942;
    font-size: 18px;
    font-weight: 700;
}
#DetailRatingEmpty {
    color: #6b7280;
    font-size: 14px;
}
#DetailMeta {
    color: #8b93a1;
    font-size: 12px;
}
#DetailDivider {
    color: #262b36;
}
#DetailSection {
    font-size: 14px;
    font-weight: 600;
    color: #e8eaed;
}
#DetailSummary {
    color: #c3c9d4;
    font-size: 13px;
    line-height: 1.8;
}
#DetailSummaryLoading {
    color: #8b93a1;
    font-size: 13px;
    font-style: italic;
}
#DetailScroll {
    background-color: #1e222b;
    border: 1px solid #262b36;
    border-radius: 10px;
}

/* ---------- 状态栏 / 提示 ---------- */
QStatusBar {
    background-color: #171a21;
    color: #8b93a1;
    border-top: 1px solid #262b36;
}
QToolTip {
    background-color: #1e222b;
    color: #e8eaed;
    border: 1px solid #2c3240;
    border-radius: 6px;
    padding: 6px;
}
"""