# 豆瓣热映电影工具

基于 **PySide6 + LangGraph** 的桌面小工具：按城市查看豆瓣正在热映电影，支持关键词搜索；真实模式下由 LangGraph 编排「请求 → 重试 → LLM 结构化提取」，GUI 只负责调用与展示，网络/LLM 均在子线程执行，异常弹窗提示，不闪退。

> 仅供学习演示。豆瓣网页结构与反爬策略经常变化，抓取结果不稳定，请勿用于生产或商业用途。

---

## 技术栈

| 依赖 | 用途 |
|------|------|
| **PySide6** | 桌面 GUI（窗口、卡片、线程、弹窗） |
| **LangGraph** | 编排抓取流程（请求 / 分支 / 重试 / LLM 提取） |
| **LangChain + langchain-openai** | LLM 调用与结构化输出 |
| **OpenAI SDK** | 兼容官方 OpenAI 与 DeepSeek 等 OpenAI 协议接口 |
| **requests** | HTTP 请求（随机 UA、延时） |
| **beautifulsoup4** (`bs4`) | 清洗 HTML 后交给 LLM；详情页辅助解析 |
| **PyInstaller** | 打包为 Windows 单文件 `.exe` |

---

## LangGraph 流程

```
城市 + 搜索词
    → prepare_params（拼热映 URL）
    → fetch_page（单次请求网页）
    → 分支判断
         ├─ success      → llm_extract（LLM 结构化：名称/评分/海报/简介）→ END
         ├─ 403/超时/网络 且未超重试 → bump_retry（最多 2 次）→ fetch_page
         └─ 重试用尽 / 其它失败 → finalize_failure → END
```

异常弹窗区分：

- **反爬拦截**（HTTP 403/429、验证码页等）
- **网络错误**（超时、连接失败等）
- **LLM 解析失败**（Key 缺失、结构化输出异常等）

演示模式（`USE_DEMO_DATA=True`）**不走** LangGraph 与网络请求。

---

## 仓库结构

```
douban-movie-tool/
├── README.md
├── requirements.txt
├── .env.example              # LLM Key 示例
├── .gitignore
├── douban-movie-tool.spec    # PyInstaller 配置
├── dist/                     # 打包输出
│   └── 豆瓣热映电影工具.exe
└── src/
    ├── main.py               # 入口
    ├── config.py             # USE_DEMO_DATA / 重试 / LLM 配置
    ├── models.py
    ├── paths.py
    ├── graph/                # LangGraph 编排
    │   ├── state.py
    │   ├── nodes.py
    │   ├── llm_extract.py
    │   └── workflow.py
    ├── service/
    │   ├── movie_service.py  # 门面：演示 or 调 graph
    │   ├── http_client.py    # 单次请求 + 状态分类
    │   └── movie_urls.py
    ├── thread/
    │   └── movie_thread.py   # QThread 调 service/graph
    └── ui/
        └── main_window.py
```

---

## 本地运行

### 1. 环境

- Windows 10/11（推荐）
- Python 3.10+（建议 3.11）

### 2. 安装依赖

```bash
python -m pip install -r requirements.txt
```

### 3. 演示 / 真实模式

编辑 `src/config.py`：

```python
USE_DEMO_DATA = True   # 演示数据：不走 LangGraph / 网络 / LLM
USE_DEMO_DATA = False  # 真实模式：LangGraph + 请求 + LLM
```

真实模式需配置 LLM（DeepSeek 或 OpenAI），可参考 `.env.example`：

```bash
# PowerShell 示例（DeepSeek）
$env:DEEPSEEK_API_KEY="sk-xxx"
$env:LLM_PROVIDER="deepseek"
$env:LLM_BASE_URL="https://api.deepseek.com"
$env:LLM_MODEL="deepseek-chat"
```

也可用 `OPENAI_API_KEY` / `LLM_API_KEY`。

其它可调：`REQUEST_TIMEOUT`、`MAX_RETRIES`（默认 2）、`DELAY_RANGE`（1～3 秒）。

### 4. 启动

```bash
python src/main.py
```

---

## PyInstaller 打包

```bash
python -m pip install -r requirements.txt
pyinstaller douban-movie-tool.spec
```

输出：`dist/豆瓣热映电影工具.exe`

- onefile、无控制台窗口  
- 改 `USE_DEMO_DATA` 或依赖后需重新打包  
- 真实模式 exe 仍需本机配置对应 API Key 环境变量  

---

## GitHub 交付

1. 推送本仓库  
2. 本地打出 exe  
3. 在 **Releases** 上传 `豆瓣热映电影工具.exe`  
4. 说明演示/真实模式与 LLM Key 配置方式  

---

## 注意事项

- 请合理控制请求频率；已内置随机 UA 与 1～3 秒延时，图内最多重试 2 次  
- 频繁 403 时请改用演示数据或稍后再试  
- 本项目不提供绕过豆瓣反爬的方法  
