#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
浏览器插件更新器 - 启动脚本
Browser Extension Updater - Launcher Script
"""

import sys
import argparse
import os
from pathlib import Path


def get_app_dir() -> Path:
    """获取应用程序所在目录（支持 PyInstaller 打包后的 exe）"""
    if getattr(sys, 'frozen', False):
        # PyInstaller 打包后的 exe
        return Path(sys.executable).parent
    else:
        # 直接运行 Python 脚本
        return Path(__file__).parent


def get_default_config_path() -> str:
    """获取默认配置文件路径"""
    return str(get_app_dir() / "config.json")


# 切换工作目录到应用程序所在目录
os.chdir(get_app_dir())

# 添加 src 目录到路径
sys.path.insert(0, str(get_app_dir()))


def main():
    default_config = get_default_config_path()
    
    parser = argparse.ArgumentParser(description="浏览器插件版本检查与更新程序")
    parser.add_argument("command", nargs="?", default="ui", 
                       choices=["ui", "check", "update"],
                       help="命令: ui(配置界面), check(检查更新), update(执行更新)")
    parser.add_argument("-c", "--config", default=default_config, help="配置文件路径")
    parser.add_argument("-n", "--name", help="指定插件名称")
    parser.add_argument("-f", "--force", action="store_true", help="强制更新")
    parser.add_argument("-v", "--verbose", action="store_true", help="详细输出")
    parser.add_argument("-s", "--silent", action="store_true", help="静默模式（用于后台任务）")
    
    args = parser.parse_args()
    
    if args.command == "ui":
        # 启动配置界面
        from src.ui import run_config_ui
        run_config_ui(args.config)
    
    elif args.command == "check":
        # 检查更新
        from src.config import load_and_validate_config
        from src.main import ExtensionUpdater
        
        try:
            config = load_and_validate_config(args.config)
        except FileNotFoundError:
            print(f"配置文件不存在: {args.config}")
            print("请先运行 'python run.py ui' 创建配置")
            return 1
        except Exception as e:
            print(f"加载配置失败: {e}")
            return 1
        
        updater = ExtensionUpdater(config.settings)
        extensions = config.extensions
        
        if args.name:
            extensions = [e for e in extensions if e.name == args.name]
            if not extensions:
                print(f"未找到插件: {args.name}")
                return 1
        
        print("检查插件更新...\n")
        for ext in extensions:
            try:
                info = updater.check_update(ext)
                local_ver = info.local_version or "未安装"
                status = "🔄 需要更新" if info.needs_update else "✅ 已是最新"
                print(f"📦 {info.extension_name}")
                print(f"   本地: {local_ver} -> 远程: {info.remote_version}")
                print(f"   状态: {status}\n")
            except Exception as e:
                print(f"❌ 检查 {ext.name} 失败: {e}\n")
    
    elif args.command == "update":
        # 执行更新
        if args.silent:
            # 静默模式 - 用于后台任务
            from src.scheduler import check_and_update_silent
            check_and_update_silent(args.config)
            return 0
        
        from src.config import load_and_validate_config
        from src.main import ExtensionUpdater
        
        try:
            config = load_and_validate_config(args.config)
        except FileNotFoundError:
            print(f"配置文件不存在: {args.config}")
            return 1
        except Exception as e:
            print(f"加载配置失败: {e}")
            return 1
        
        updater = ExtensionUpdater(config.settings)
        extensions = config.extensions
        
        if args.name:
            extensions = [e for e in extensions if e.name == args.name]
        
        print("检查并更新插件...\n")
        for ext in extensions:
            try:
                result = updater.update_extension(ext, force=args.force)
                if result:
                    print(f"✅ {ext.name} 更新成功: {result}")
                    print(updater.installer.get_install_instructions(ext.browser))
                else:
                    print(f"ℹ️ {ext.name} 无需更新")
            except Exception as e:
                print(f"❌ 更新 {ext.name} 失败: {e}")
    
    return 0


if __name__ == "__main__":
    sys.exit(main())
