# -*- coding: utf-8 -*-
"""
日志工具模块
Logging utilities for the browser extension updater.
"""

import logging
import sys
from typing import Optional

from rich.console import Console
from rich.logging import RichHandler


# 全局 Console 实例
console = Console()


def setup_logger(
    name: str = "browser_extension_updater",
    level: int = logging.INFO,
    verbose: bool = False
) -> logging.Logger:
    """设置并返回日志记录器
    
    Args:
        name: 日志记录器名称
        level: 日志级别
        verbose: 是否显示详细日志
        
    Returns:
        配置好的 Logger 实例
    """
    logger = logging.getLogger(name)
    
    if logger.handlers:
        return logger
    
    if verbose:
        level = logging.DEBUG
    
    logger.setLevel(level)
    
    # 使用 Rich 处理器美化输出
    handler = RichHandler(
        console=console,
        show_time=verbose,
        show_path=verbose,
        rich_tracebacks=True
    )
    handler.setLevel(level)
    
    formatter = logging.Formatter("%(message)s")
    handler.setFormatter(formatter)
    
    logger.addHandler(handler)
    
    return logger


def get_logger(name: str = "browser_extension_updater") -> logging.Logger:
    """获取日志记录器"""
    return logging.getLogger(name)


class Logger:
    """日志工具类"""
    
    def __init__(self, verbose: bool = False):
        self.verbose = verbose
        self._logger = setup_logger(verbose=verbose)
    
    def info(self, message: str):
        """输出信息日志"""
        self._logger.info(message)
    
    def debug(self, message: str):
        """输出调试日志"""
        self._logger.debug(message)
    
    def warning(self, message: str):
        """输出警告日志"""
        self._logger.warning(message)
    
    def error(self, message: str):
        """输出错误日志"""
        self._logger.error(message)
    
    def success(self, message: str):
        """输出成功信息"""
        console.print(f"[green]✅ {message}[/green]")
    
    def fail(self, message: str):
        """输出失败信息"""
        console.print(f"[red]❌ {message}[/red]")


def print_header(title: str):
    """打印标题"""
    console.print(f"\n[bold blue]{'=' * 50}[/bold blue]")
    console.print(f"[bold blue]{title:^50}[/bold blue]")
    console.print(f"[bold blue]{'=' * 50}[/bold blue]\n")


def print_section(title: str):
    """打印章节标题"""
    console.print(f"\n[bold cyan]▶ {title}[/bold cyan]")
    console.print(f"[cyan]{'-' * 40}[/cyan]")


def print_status(message: str, status: str = "info"):
    """打印状态信息"""
    icons = {
        "info": "[blue]ℹ️[/blue]",
        "success": "[green]✅[/green]",
        "warning": "[yellow]⚠️[/yellow]",
        "error": "[red]❌[/red]",
        "update": "[magenta]🔄[/magenta]",
        "download": "[cyan]⬇️[/cyan]",
        "install": "[green]📥[/green]",
    }
    icon = icons.get(status, icons["info"])
    console.print(f"{icon} {message}")


from rich.table import Table
from typing import List


def print_update_table(updates: List[dict]):
    """打印更新检查结果表格
    
    Args:
        updates: 更新信息列表，每个元素包含:
            - name: 插件名称
            - local_version: 本地版本
            - remote_version: 远程版本
            - needs_update: 是否需要更新
    """
    table = Table(title="插件更新检查结果")
    
    table.add_column("插件名称", style="cyan", no_wrap=True)
    table.add_column("本地版本", style="yellow")
    table.add_column("远程版本", style="green")
    table.add_column("状态", justify="center")
    
    for update in updates:
        name = update.get("name", "Unknown")
        local_ver = update.get("local_version") or "未安装"
        remote_ver = update.get("remote_version", "Unknown")
        needs_update = update.get("needs_update", False)
        
        if needs_update:
            status = "[bold red]需要更新[/bold red]"
        else:
            status = "[bold green]已是最新[/bold green]"
        
        table.add_row(name, local_ver, remote_ver, status)
    
    console.print(table)


def create_progress_callback():
    """创建下载进度回调函数"""
    from rich.progress import Progress, BarColumn, DownloadColumn, TransferSpeedColumn
    
    progress = Progress(
        "[progress.description]{task.description}",
        BarColumn(),
        "[progress.percentage]{task.percentage:>3.0f}%",
        DownloadColumn(),
        TransferSpeedColumn(),
        console=console
    )
    
    task_id = None
    
    def callback(downloaded: int, total: int, percentage: float):
        nonlocal task_id
        if task_id is None and total:
            task_id = progress.add_task("下载中...", total=total)
            progress.start()
        if task_id is not None:
            progress.update(task_id, completed=downloaded)
    
    return progress, callback
