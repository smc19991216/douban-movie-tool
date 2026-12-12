# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller 打包配置：输出 dist/豆瓣热映电影工具.exe

用法（在项目根目录）:
    python -m pip install -r requirements.txt
    pyinstaller douban-movie-tool.spec
"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(SPECPATH).resolve()
SRC = ROOT / "src"

a = Analysis(
    [str(SRC / "main.py")],
    pathex=[str(SRC)],
    binaries=[],
    datas=[],
    hiddenimports=[
        # 项目模块（按包逐个声明，避免动态导入漏收集）
        "config",
        "models",
        "paths",
        "data",
        "data.http_client",
        "data.parser",
        "data.repository",
        "services",
        "services.movie_service",
        "ui",
        "ui.main_window",
        "ui.detail_dialog",
        "ui.styles",
        "widgets",
        "widgets.movie_card",
        "widgets.loading_overlay",
        "widgets.message_view",
        "widgets.poster_loader",
        "workers",
        "workers.workers",
        # 第三方依赖
        "requests",
        "urllib3",
        "certifi",
        "charset_normalizer",
        "idna",
        "bs4",
        "soupsieve",
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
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