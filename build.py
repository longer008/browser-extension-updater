#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
打包脚本 - 使用 PyInstaller 打包为可执行文件
"""

import subprocess
import sys
import shutil
from pathlib import Path


def build():
    """打包为单个可执行文件"""
    
    # 检查 PyInstaller
    try:
        import PyInstaller
    except ImportError:
        print("正在安装 PyInstaller...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", "pyinstaller"])
    
    # 清理旧的构建文件
    for d in ["build", "dist"]:
        if Path(d).exists():
            shutil.rmtree(d)
    
    # PyInstaller 参数
    args = [
        "pyinstaller",
        "--onefile",                    # 打包为单个文件
        "--windowed",                   # 无控制台窗口 (GUI)
        "--name=BrowserExtensionUpdater",
        "--icon=assets/icon.ico",       # 图标 (如果存在)
        "--add-data=config.example.json;.",
        "run.py"
    ]
    
    # 如果图标不存在，移除图标参数
    if not Path("assets/icon.ico").exists():
        args = [a for a in args if not a.startswith("--icon")]
    
    print("开始打包...")
    print(f"命令: {' '.join(args)}")
    
    result = subprocess.run(args)
    
    if result.returncode == 0:
        print("\n✅ 打包成功!")
        print(f"可执行文件位置: dist/BrowserExtensionUpdater.exe")
    else:
        print("\n❌ 打包失败")
        sys.exit(1)


def build_console():
    """打包为带控制台的可执行文件（用于调试）"""
    
    try:
        import PyInstaller
    except ImportError:
        subprocess.check_call([sys.executable, "-m", "pip", "install", "pyinstaller"])
    
    for d in ["build", "dist"]:
        if Path(d).exists():
            shutil.rmtree(d)
    
    args = [
        "pyinstaller",
        "--onefile",
        "--console",                    # 带控制台
        "--name=BrowserExtensionUpdater-debug",
        "run.py"
    ]
    
    subprocess.run(args)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "debug":
        build_console()
    else:
        build()
