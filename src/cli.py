# -*- coding: utf-8 -*-
"""
命令行接口模块
CLI module for the browser extension updater.
"""

import click
from pathlib import Path
from typing import Optional

from .config import load_config, load_and_validate_config, Config
from .main import ExtensionUpdater, UpdateInfo


@click.group()
@click.option('--config', '-c', default='config.json', help='配置文件路径')
@click.option('--verbose', '-v', is_flag=True, help='显示详细日志')
@click.pass_context
def cli(ctx, config: str, verbose: bool):
    """浏览器插件版本检查与更新程序"""
    ctx.ensure_object(dict)
    ctx.obj['config_path'] = config
    ctx.obj['verbose'] = verbose


@cli.command()
@click.option('--name', '-n', default=None, help='指定插件名称')
@click.pass_context
def check(ctx, name: Optional[str]):
    """检查插件更新"""
    config_path = ctx.obj['config_path']
    verbose = ctx.obj['verbose']
    
    try:
        config = load_and_validate_config(config_path)
    except Exception as e:
        click.echo(f"加载配置文件失败: {e}", err=True)
        return
    
    updater = ExtensionUpdater(config.settings)
    
    extensions = config.extensions
    if name:
        extensions = [ext for ext in extensions if ext.name == name]
        if not extensions:
            click.echo(f"未找到插件: {name}", err=True)
            return
    
    click.echo("检查插件更新...\n")
    
    for ext_config in extensions:
        try:
            update_info = updater.check_update(ext_config)
            _print_update_info(update_info, verbose)
        except Exception as e:
            click.echo(f"检查 {ext_config.name} 失败: {e}", err=True)


def _print_update_info(info: UpdateInfo, verbose: bool = False):
    """打印更新信息"""
    status = "🔄 需要更新" if info.needs_update else "✅ 已是最新"
    local_ver = info.local_version or "未安装"
    
    click.echo(f"📦 {info.extension_name}")
    click.echo(f"   本地版本: {local_ver}")
    click.echo(f"   远程版本: {info.remote_version}")
    click.echo(f"   状态: {status}")
    
    if verbose and info.asset:
        click.echo(f"   下载文件: {info.asset.name}")
        click.echo(f"   文件大小: {info.asset.size / 1024 / 1024:.2f} MB")
    
    click.echo()


@cli.command()
@click.option('--name', '-n', default=None, help='指定插件名称')
@click.option('--force', '-f', is_flag=True, help='强制更新')
@click.pass_context
def update(ctx, name: Optional[str], force: bool):
    """检查并更新插件"""
    config_path = ctx.obj['config_path']
    verbose = ctx.obj['verbose']
    
    try:
        config = load_and_validate_config(config_path)
    except Exception as e:
        click.echo(f"加载配置文件失败: {e}", err=True)
        return
    
    updater = ExtensionUpdater(config.settings)
    
    extensions = config.extensions
    if name:
        extensions = [ext for ext in extensions if ext.name == name]
        if not extensions:
            click.echo(f"未找到插件: {name}", err=True)
            return
    
    click.echo("检查并更新插件...\n")
    
    for ext_config in extensions:
        try:
            click.echo(f"📦 处理 {ext_config.name}...")
            
            update_info = updater.check_update(ext_config)
            
            if not update_info.needs_update and not force:
                click.echo(f"   ✅ 已是最新版本 ({update_info.local_version})\n")
                continue
            
            if update_info.asset is None:
                click.echo(f"   ⚠️ 未找到匹配的下载文件\n")
                continue
            
            # 下载
            click.echo(f"   ⬇️ 下载 {update_info.asset.name}...")
            file_path = updater.download_update(update_info)
            click.echo(f"   ✅ 下载完成: {file_path}")
            
            # 安装
            if config.settings.auto_install:
                click.echo(f"   📥 安装中...")
                installed_path = updater.install_update(
                    file_path, ext_config, update_info.remote_version
                )
                click.echo(f"   ✅ 安装完成: {installed_path}")
                click.echo(updater.installer.get_install_instructions(ext_config.browser))
            else:
                click.echo(f"   ℹ️ 自动安装已禁用，请手动安装")
            
            click.echo()
            
        except Exception as e:
            click.echo(f"   ❌ 更新失败: {e}\n", err=True)


def main():
    """CLI 入口点"""
    cli(obj={})


if __name__ == "__main__":
    main()
