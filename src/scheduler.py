# -*- coding: utf-8 -*-
"""
后台任务调度器
使用 Windows 任务计划程序实现定时检查更新
"""

import subprocess
import sys
import os
from pathlib import Path
from datetime import datetime, timedelta
import json


class TaskScheduler:
    """Windows 任务计划程序管理器"""
    
    TASK_NAME = "BrowserExtensionUpdater"
    
    @staticmethod
    def _get_app_dir() -> Path:
        """获取应用程序所在目录（支持 PyInstaller 打包后的 exe）"""
        if getattr(sys, 'frozen', False):
            return Path(sys.executable).parent
        else:
            return Path(__file__).parent.parent
    
    @staticmethod
    def _get_python_path() -> str:
        """获取 Python 解释器路径"""
        return sys.executable
    
    @classmethod
    def _get_script_path(cls) -> str:
        """获取更新脚本路径"""
        if getattr(sys, 'frozen', False):
            # 打包后直接使用 exe
            return sys.executable
        return str(cls._get_app_dir() / "run.py")
    
    @classmethod
    def _get_config_path(cls) -> str:
        """获取配置文件路径"""
        return str(cls._get_app_dir() / "config.json")
    
    @classmethod
    def is_task_exists(cls) -> bool:
        """检查任务是否已存在"""
        try:
            result = subprocess.run(
                ["schtasks", "/Query", "/TN", cls.TASK_NAME],
                capture_output=True,
                text=True,
                creationflags=subprocess.CREATE_NO_WINDOW
            )
            return result.returncode == 0
        except Exception:
            return False
    
    @classmethod
    def get_task_info(cls) -> dict:
        """获取任务信息"""
        if not cls.is_task_exists():
            return {"exists": False}
        
        try:
            result = subprocess.run(
                ["schtasks", "/Query", "/TN", cls.TASK_NAME, "/FO", "LIST", "/V"],
                capture_output=True,
                text=True,
                creationflags=subprocess.CREATE_NO_WINDOW
            )
            if result.returncode == 0:
                info = {"exists": True, "raw": result.stdout}
                for line in result.stdout.split('\n'):
                    if '状态:' in line or 'Status:' in line:
                        info["status"] = line.split(':')[-1].strip()
                    elif '下次运行时间:' in line or 'Next Run Time:' in line:
                        info["next_run"] = line.split(':', 1)[-1].strip()
                return info
        except Exception as e:
            return {"exists": True, "error": str(e)}
        
        return {"exists": True}
    
    @classmethod
    def create_task(cls, interval_hours: int = 24, config_path: str = None) -> tuple:
        """创建定时任务"""
        script_path = cls._get_script_path()
        app_dir = str(cls._get_app_dir())
        config_path = config_path or cls._get_config_path()
        
        # 根据是否打包构建命令
        if getattr(sys, 'frozen', False):
            # 打包后的 exe，直接运行
            command = f'cmd /c "cd /d "{app_dir}" && "{script_path}" update --config "{config_path}" --silent"'
        else:
            # Python 脚本
            python_path = cls._get_python_path()
            command = f'cmd /c "cd /d "{app_dir}" && "{python_path}" "{script_path}" update --config "{config_path}" --silent"'
        
        now = datetime.now()
        start_time = (now + timedelta(hours=1)).replace(minute=0, second=0, microsecond=0)
        start_time_str = start_time.strftime("%H:%M")
        start_date_str = start_time.strftime("%Y/%m/%d")
        
        if cls.is_task_exists():
            cls.delete_task()
        
        try:
            result = subprocess.run(
                [
                    "schtasks", "/Create",
                    "/TN", cls.TASK_NAME,
                    "/TR", command,
                    "/SC", "HOURLY",
                    "/MO", str(interval_hours),
                    "/ST", start_time_str,
                    "/SD", start_date_str,
                    "/F"
                ],
                capture_output=True,
                text=True,
                creationflags=subprocess.CREATE_NO_WINDOW
            )
            
            if result.returncode == 0:
                return True, f"任务已创建，每 {interval_hours} 小时检查一次更新"
            else:
                return False, f"创建失败: {result.stderr or result.stdout}"
        except Exception as e:
            return False, f"创建失败: {e}"
    
    @classmethod
    def delete_task(cls) -> tuple:
        """删除定时任务"""
        if not cls.is_task_exists():
            return True, "任务不存在"
        
        try:
            result = subprocess.run(
                ["schtasks", "/Delete", "/TN", cls.TASK_NAME, "/F"],
                capture_output=True,
                text=True,
                creationflags=subprocess.CREATE_NO_WINDOW
            )
            
            if result.returncode == 0:
                return True, "任务已删除"
            else:
                return False, f"删除失败: {result.stderr or result.stdout}"
        except Exception as e:
            return False, f"删除失败: {e}"
    
    @classmethod
    def run_task_now(cls) -> tuple:
        """立即运行任务"""
        if not cls.is_task_exists():
            return False, "任务不存在，请先启用后台任务"
        
        try:
            result = subprocess.run(
                ["schtasks", "/Run", "/TN", cls.TASK_NAME],
                capture_output=True,
                text=True,
                creationflags=subprocess.CREATE_NO_WINDOW
            )
            
            if result.returncode == 0:
                return True, "任务已触发运行"
            else:
                return False, f"运行失败: {result.stderr or result.stdout}"
        except Exception as e:
            return False, f"运行失败: {e}"


def check_and_update_silent(config_path: str):
    """静默检查并更新（供任务计划程序调用）"""
    from .config import load_config
    from .main import ExtensionUpdater
    from .updater import VersionComparator
    from .github import GitHubClient
    from .browser import ChromeExtensionReader, EdgeExtensionReader
    
    # 获取应用程序目录（支持打包后的 exe）
    if getattr(sys, 'frozen', False):
        app_dir = Path(sys.executable).parent
    else:
        app_dir = Path(__file__).parent.parent
    
    # 切换到应用程序目录，确保相对路径正确
    os.chdir(app_dir)
    
    # 使用 LogManager 记录日志（与 UI 共享日志文件）
    from .ui import LogManager
    log_mgr = LogManager(str(app_dir / "logs"))
    
    log_mgr.log("===== 后台任务开始 =====")
    
    try:
        config = load_config(config_path)
    except Exception as e:
        log_mgr.log(f"加载配置失败: {e}")
        return
    
    settings = config.settings
    
    def get_reader(browser: str, profile: str = ""):
        if browser == "chrome":
            return ChromeExtensionReader(profile=profile or None)
        return EdgeExtensionReader(profile=profile or None)
    
    updated_list = []
    downloaded_list = []
    failed_list = []
    
    for ext in config.extensions:
        try:
            log_mgr.log(f"检查 {ext.name}...")
            
            if ext.custom_path:
                manifest_path = Path(ext.custom_path) / "manifest.json"
                if manifest_path.exists():
                    with open(manifest_path, "r", encoding="utf-8") as f:
                        local_ver = json.load(f).get("version")
                else:
                    local_ver = None
            else:
                profile = settings.chrome_profile if ext.browser == "chrome" else settings.edge_profile
                reader = get_reader(ext.browser, profile)
                local_ver = reader.get_extension_version(ext.extension_id)
            
            client = GitHubClient(github_token=settings.github_token, timeout=settings.timeout)
            release = client.get_latest_release(ext.github_repo)
            remote_ver = release.tag_name.lstrip("vV")
            
            # 记录检查
            log_mgr.record_check(ext.name, local_ver or "未安装", remote_ver)
            
            needs_update = False
            if local_ver is None:
                needs_update = True
            else:
                try:
                    needs_update = VersionComparator.needs_update(local_ver, remote_ver)
                except:
                    needs_update = local_ver != remote_ver
            
            if needs_update:
                log_mgr.log(f"{ext.name}: 发现更新 {local_ver or '未安装'} -> {remote_ver}")
                
                asset = client.find_matching_asset(release, ext.asset_pattern)
                if asset:
                    updater = ExtensionUpdater(settings)
                    download_dir = Path(settings.download_dir)
                    download_dir.mkdir(parents=True, exist_ok=True)
                    dest_path = download_dir / asset.name
                    
                    downloaded = updater.downloader.download(
                        url=asset.browser_download_url,
                        dest_path=dest_path,
                        expected_size=asset.size
                    )
                    
                    if ext.custom_path and settings.auto_install:
                        updater.installer.install_extension(
                            zip_path=downloaded,
                            extension_dir=Path(ext.custom_path),
                            version=remote_ver
                        )
                        log_mgr.record_update(ext.name, remote_ver)
                        updated_list.append(ext.name)
                        # 删除下载的压缩包
                        try:
                            downloaded.unlink()
                            log_mgr.log(f"{ext.name}: 已清理临时文件")
                        except Exception as del_err:
                            log_mgr.log(f"{ext.name}: 清理临时文件失败 - {del_err}")
                    else:
                        log_mgr.log(f"{ext.name}: 已下载到 {downloaded}，请手动安装")
                        downloaded_list.append(ext.name)
                else:
                    log_mgr.log(f"{ext.name}: 未找到匹配的资源文件")
                    failed_list.append(ext.name)
                
        except Exception as e:
            log_mgr.log(f"{ext.name}: 检查失败 - {e}")
            failed_list.append(ext.name)
    
    # 发送系统通知
    from .notifier import notify_update_complete, notify
    
    if updated_list or downloaded_list:
        notify_update_complete(updated_list + downloaded_list, failed_list if failed_list else None)
    elif failed_list:
        notify("更新检查完成", f"{len(failed_list)} 个插件检查失败")
    
    log_mgr.log(f"===== 后台任务完成: 更新 {len(updated_list)}, 下载 {len(downloaded_list)}, 失败 {len(failed_list)} =====")


if __name__ == "__main__":
    print(f"任务存在: {TaskScheduler.is_task_exists()}")
    print(f"任务信息: {TaskScheduler.get_task_info()}")
