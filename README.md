# 豆瓣热映电影桌面端工具

基于 **Python + PyQt6** 的 Windows 桌面小工具：按城市浏览豆瓣正在热映的电影，支持城市切换、关键词搜索、电影详情弹窗，深色现代 UI，可打包为单文件 `.exe`。

![Python](https://img.shields.io/badge/Python-3.10%2B-blue)
![PyQt6](https://img.shields.io/badge/UI-PyQt6-41cd52)
![Platform](https://img.shields.io/badge/Platform-Windows-lightgrey)

> 仅供学习与个人使用。豆瓣的页面结构和反爬策略经常变化，抓取结果可能不稳定；请勿高频请求或用于商业用途。

---

## 功能

- **启动即加载**：默认加载「北京」当前热映电影，支持下拉切换 10 个城市
- **顶部搜索**：在当前城市范围内按片名实时搜索（250ms 防抖）
- **网格展示**：一行 4 张卡片，窗口变窄时自动减少列数；卡片包含海报、片名、评分
  - 无海报 → 显示占位文字「暂无海报」
  - 无评分 → 显示「暂无评分」
- **详情弹窗**：点击卡片弹出，展示海报、片名、评分、导演/主演/类型、剧情简介
- **网络健壮性**：加载动画、超时 / 反爬 / 接口异常 / 空数据均有友好提示，异常不崩溃
- **访问受限降级**：切换城市遇到反爬限制时，自动展示该城市上次成功加载的本地缓存（`.cache/city_cache.json`），状态栏注明缓存时间；无缓存时给出稍后重试的提示
- **深色主题**：圆角卡片、统一间距、滚动区域自适应
- **海报异步加载**：携带图片专用请求头与 Referer 规避防盗链，失败按递增间隔重试，加载中 / 成功 / 失败状态实时刷新 UI；最终失败回退「暂无海报」
- **详情简介按需抓取**：点击卡片后单独请求该电影详情页解析剧情简介，解析失败才显示「暂无剧情简介」（结果带缓存）
- **海报缓存**：下载过的海报缓存在本地 `.cache/posters`，二次打开秒加载
- **反爬友好**：随机浏览器 UA、完整请求头、随机请求间隔、海报并发上限 4、失败重试有上限

---

## 技术栈

| 组件 | 用途 |
|------|------|
| **PyQt6** | 桌面 UI（窗口、卡片、弹窗、线程） |
| **requests** | HTTP 请求（随机会话头、超时、异常分类） |
| **beautifulsoup4** | 解析豆瓣热映页 HTML |
| **QThread** | 网络请求与海报下载全部在子线程，UI 不卡顿 |
| **PyInstaller** | 打包为 Windows 单文件 exe |

---

## 项目结构

```
douban-movie-tool/
├── README.md
├── requirements.txt
├── douban-movie-tool.spec     # PyInstaller 打包配置
├── dist/                     # 打包输出（exe）
└── src/
    ├── main.py               # 入口：QApplication + 全局异常兜底
    ├── config.py             # 全局配置（超时、间隔、城市、UA、文案常量）
    ├── models.py             # 数据模型：Movie / FetchResult
    ├── paths.py               # 路径工具（兼容打包环境）
    ├── data/                 # ── 数据请求层 ──
    │   ├── http_client.py    # 会话、请求头、延时、异常分类
    │   ├── parser.py         # HTML → Movie 列表
    │   └── repository.py     # 组合请求 + 解析，返回 FetchResult
    ├── services/             # ── 业务逻辑层 ──
    │   └── movie_service.py  # 城市加载、结果缓存、关键字搜索
    ├── workers/
    │   └── workers.py        # QThread：电影拉取 / 海报下载 / 详情简介
    ├── widgets/              # ── 通用控件 ──
    │   ├── movie_card.py
    │   ├── loading_overlay.py
    │   ├── message_view.py
    │   └── poster_loader.py  # 海报内存 + 磁盘缓存
    └── ui/                   # ── UI 视图层 ──
        ├── main_window.py    # 主窗口、网格布局、搜索、状态切换
        ├── detail_dialog.py  # 详情弹窗
        └── styles.py         # 深色主题 QSS
```

**分层说明**：`data`（请求）→ `services`（业务）→ `ui/widgets`（视图），各层单向依赖，业务层与数据层不依赖任何 UI 框架，便于单独测试。

---

## 本地运行

### 1. 环境要求

- Windows 10 / 11（也兼容 macOS / Linux，仅界面字体表现略有差异）
- Python 3.10+（建议 3.11）
- 依赖：`PyQt6`、`requests`、`beautifulsoup4`（打包另需 `pyinstaller`），见 `requirements.txt`

### 2. 创建虚拟环境并安装依赖

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

### 3. 启动

```powershell
python src/main.py
```

---

## 打包为 exe

项目已提供 `douban-movie-tool.spec`，在项目根目录执行：

```powershell
python -m pip install -r requirements.txt
python -m PyInstaller --noconfirm douban-movie-tool.spec
```

输出：`dist/豆瓣热映电影工具.exe`（单文件、无控制台窗口，约 37 MB）。

也可不用 spec 直接打包：

```powershell
python -m PyInstaller --noconfirm --onefile --windowed --name "豆瓣热映电影工具" --paths src src/main.py
```

> 修改源码或依赖后需重新打包；打包时 `--paths src` 不可省略，否则会找不到项目模块。
> `build/`、`dist/` 和 `*.spec.bak` 都是打包产物，已被 `.gitignore` 忽略，不需要提交。

---

## 配置项

所有可调参数集中在 `src/config.py`：

| 参数 | 默认值 | 说明 |
|------|--------|------|
| `REQUEST_TIMEOUT` | 12 | 单次请求超时（秒） |
| `DELAY_RANGE` | (0.8, 2.0) | 请求间隔随机区间（秒） |
| `MAX_RETRIES` | 1 | 列表请求失败重试次数 |
| `POSTER_MAX_CONCURRENT` | 4 | 海报同时下载数上限 |
| `IMAGE_MAX_RETRIES` | 2 | 海报下载失败重试次数 |
| `DETAIL_TIMEOUT` | 15 | 详情页请求超时（秒） |
| `DEFAULT_CITY` | 北京 | 启动默认城市 |
| `CITY_SLUGS` | 10 个城市 | 城市 → 豆瓣站点 slug |

---

## 错误处理说明

| 场景 | 表现 |
|------|------|
| 请求超时 | 提示「请求超时（N 秒），请检查网络后重试」 |
| 无法连接 | 提示检查网络 / 代理 / 防火墙（标题「网络连接失败」） |
| HTTP 403 / 429 / 503 | 提示「豆瓣暂时限制了访问，可能触发了反爬机制」（标题「访问被限制」） |
| 验证码拦截页 | 识别页面关键字后提示稍后再试 |
| 页面改版 / 解析为空 | 提示「页面解析为空：豆瓣页面可能已改版」（标题「页面解析失败」） |
| 页面正常但没有电影 | 显示「暂无数据」占位页 |
| 搜索无结果 | 保留当前网格，仅在状态栏提示；清空搜索框即恢复列表 |
| 未捕获异常 | 全局 excepthook 记录日志 + 弹窗，不闪退 |

---

## 发布记录

- **版本**：v1.0.0（窗口标题显示为 `豆瓣热映电影 v1.0.0`，与 Release 版本号一致）
- **仓库**：`<待填写：GitHub 仓库地址>`（例如 `https://github.com/<用户名>/douban-movie-tool`）
- **exe 下载方式**：打开仓库的 **Releases** 页面 → 选择 `v1.0.0` → 在 Assets 中下载 `豆瓣热映电影工具.exe`
- **运行环境**：Windows 10 / 11，免安装，双击即可运行
- 本地 `dist/` 中的 exe 只是打包产物（已被 `.gitignore` 忽略），正式分发以 Releases 附件为准

---

## 免责声明

本项目仅用于学习 Python 桌面开发与网络请求处理，不提供任何绕过豆瓣反爬机制的方法。请合理控制请求频率，尊重网站的服务条款。