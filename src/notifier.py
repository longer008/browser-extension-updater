# -*- coding: utf-8 -*-
"""
系统通知模块
Windows Toast Notification
"""

import sys
from pathlib import Path

# 尝试导入 Windows 通知库
try:
    from win10toast import ToastNotifier
    HAS_WIN10TOAST = True
except ImportError:
    HAS_WIN10TOAST = False

# 备选方案：使用 plyer
try:
    from plyer import notification as plyer_notification
    HAS_PLYER = True
except ImportError:
    HAS_PLYER = False


class Notifier:
    """系统通知管理器"""
    
    APP_NAME = "浏览器插件更新器"
    
    def __init__(self):
        self._toaster = None
        if HAS_WIN10TOAST:
            try:
                self._toaster = ToastNotifier()
            except:
                pass
    
    def notify(self, title: str, message: str, duration: int = 5):
        """
        发送系统通知
        
        Args:
            title: 通知标题
            message: 通知内容
            duration: 显示时长（秒）
        """
        # 方案1: win10toast
        if self._toaster:
            try:
                self._toaster.show_toast(
                    title=title,
                    msg=message,
                    duration=duration,
                    threaded=True
                )
                return True
            except:
                pass
        
        # 方案2: plyer
        if HAS_PLYER:
            try:
                plyer_notification.notify(
                    title=title,
                    message=message,
                    app_name=self.APP_NAME,
                    timeout=duration
                )
                return True
            except:
                pass
        
        # 方案3: PowerShell (Windows 内置)
        try:
            import subprocess
            # 使用 PowerShell 的 BurntToast 或原生通知
            ps_script = f'''
            [Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] | Out-Null
            [Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom.XmlDocument, ContentType = WindowsRuntime] | Out-Null
            $template = @"
            <toast>
                <visual>
                    <binding template="ToastText02">
                        <text id="1">{title}</text>
                        <text id="2">{message}</text>
                    </binding>
                </visual>
            </toast>
"@
            $xml = New-Object Windows.Data.Xml.Dom.XmlDocument
            $xml.LoadXml($template)
            $toast = [Windows.UI.Notifications.ToastNotification]::new($xml)
            [Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier("Browser Extension Updater").Show($toast)
            '''
            subprocess.run(
                ["powershell", "-ExecutionPolicy", "Bypass", "-Command", ps_script],
                capture_output=True,
                creationflags=subprocess.CREATE_NO_WINDOW
            )
            return True
        except:
            pass
        
        # 方案4: 简单的消息框（最后的备选）
        try:
            import ctypes
            ctypes.windll.user32.MessageBoxW(0, message, title, 0x40)  # MB_ICONINFORMATION
            return True
        except:
            pass
        
        return False
    
    def notify_update_available(self, extensions: list):
        """通知有可用更新"""
        if len(extensions) == 1:
            title = "发现插件更新"
            message = f"{extensions[0]} 有新版本可用"
        else:
            title = f"发现 {len(extensions)} 个插件更新"
            message = "、".join(extensions[:3])
            if len(extensions) > 3:
                message += f" 等 {len(extensions)} 个插件"
        
        self.notify(title, message)
    
    def notify_update_complete(self, updated: list, failed: list = None):
        """通知更新完成"""
        if updated:
            if len(updated) == 1:
                title = "插件更新完成"
                message = f"{updated[0]} 已更新到最新版本"
            else:
                title = f"{len(updated)} 个插件更新完成"
                message = "、".join(updated[:3])
                if len(updated) > 3:
                    message += f" 等已更新"
            
            if failed:
                message += f"\n{len(failed)} 个更新失败"
            
            self.notify(title, message)
        elif failed:
            self.notify("更新失败", f"{len(failed)} 个插件更新失败")


# 全局通知器实例
_notifier = None

def get_notifier() -> Notifier:
    """获取全局通知器实例"""
    global _notifier
    if _notifier is None:
        _notifier = Notifier()
    return _notifier


def notify(title: str, message: str, duration: int = 5):
    """发送通知的便捷函数"""
    return get_notifier().notify(title, message, duration)


def notify_update_available(extensions: list):
    """通知有可用更新"""
    return get_notifier().notify_update_available(extensions)


def notify_update_complete(updated: list, failed: list = None):
    """通知更新完成"""
    return get_notifier().notify_update_complete(updated, failed)
