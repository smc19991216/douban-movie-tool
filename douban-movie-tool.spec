# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller 打包配置：输出 dist/豆瓣热映电影工具.exe

用法（在项目根目录）:
    python -m pip install -r requirements.txt
    pyinstaller douban-movie-tool.spec
"""

from __future__ import annotations

from pathlib import Path

from PyInstaller.utils.hooks import collect_all

block_cipher = None

ROOT = Path(SPECPATH).resolve()
SRC = ROOT / "src"

pyside_datas, pyside_binaries, pyside_hidden = collect_all("PySide6")
bs4_datas, bs4_binaries, bs4_hidden = collect_all("bs4")

# LangGraph / LangChain 可能含动态导入，尽量收集
try:
    lg_datas, lg_binaries, lg_hidden = collect_all("langgraph")
except Exception:
    lg_datas, lg_binaries, lg_hidden = [], [], []
try:
    lco_datas, lco_binaries, lco_hidden = collect_all("langchain_openai")
except Exception:
    lco_datas, lco_binaries, lco_hidden = [], [], []

a = Analysis(
    [str(SRC / "main.py")],
    pathex=[str(SRC), str(ROOT)],
    binaries=pyside_binaries + bs4_binaries + lg_binaries + lco_binaries,
    datas=pyside_datas + bs4_datas + lg_datas + lco_datas,
    hiddenimports=[
        "config",
        "models",
        "paths",
        "service",
        "service.movie_service",
        "service.http_client",
        "service.movie_urls",
        "thread",
        "thread.movie_thread",
        "ui",
        "ui.main_window",
        "graph",
        "graph.state",
        "graph.nodes",
        "graph.workflow",
        "graph.llm_extract",
        "requests",
        "urllib3",
        "certifi",
        "charset_normalizer",
        "idna",
        "bs4",
        "soupsieve",
        "langgraph",
        "langgraph.graph",
        "langchain",
        "langchain_openai",
        "langchain_core",
        "openai",
        "pydantic",
        *pyside_hidden,
        *bs4_hidden,
        *lg_hidden,
        *lco_hidden,
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name="豆瓣热映电影工具",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
