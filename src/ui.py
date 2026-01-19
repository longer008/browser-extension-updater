# -*- coding: utf-8 -*-
"""UI 配置界面模块"""

import json
import tkinter as tk
from tkinter import ttk, messagebox, filedialog, scrolledtext, simpledialog
from pathlib import Path
from typing import Optional
import sys
import threading
from datetime import datetime
import requests
from requests.auth import HTTPBasicAuth, HTTPDigestAuth
import hashlib
import base64
import os

# 加密相关
try:
    from cryptography.fernet import Fernet
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
    HAS_CRYPTO = True
except ImportError:
    HAS_CRYPTO = False

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).parent.parent))
    from src.config import ExtensionConfig, Settings, Config, load_config
    from src.github import GitHubClient
    from src.browser import ChromeExtensionReader, EdgeExtensionReader
    from src.scheduler import TaskScheduler
    from src.notifier import notify_update_available, notify_update_complete
else:
    from .config import ExtensionConfig, Settings, Config, load_config
    from .github import GitHubClient
    from .browser import ChromeExtensionReader, EdgeExtensionReader
    from .scheduler import TaskScheduler
    from .notifier import notify_update_available, notify_update_complete


class BackupCrypto:
    """备份加密/解密工具"""
    SALT_SIZE = 16
    
    @staticmethod
    def _derive_key(password: str, salt: bytes) -> bytes:
        """从密码派生加密密钥"""
        if HAS_CRYPTO:
            kdf = PBKDF2HMAC(
                algorithm=hashes.SHA256(),
                length=32,
                salt=salt,
                iterations=100000,
            )
            return base64.urlsafe_b64encode(kdf.derive(password.encode()))
        else:
            # 简单的密钥派生（不推荐用于生产环境）
            key = hashlib.pbkdf2_hmac('sha256', password.encode(), salt, 100000)
            return base64.urlsafe_b64encode(key)
    
    @staticmethod
    def encrypt(data: bytes, password: str) -> bytes:
        """加密数据"""
        salt = os.urandom(BackupCrypto.SALT_SIZE)
        key = BackupCrypto._derive_key(password, salt)
        
        if HAS_CRYPTO:
            f = Fernet(key)
            encrypted = f.encrypt(data)
        else:
            # 简单的 XOR 加密（仅作为后备方案）
            key_bytes = base64.urlsafe_b64decode(key)
            encrypted = bytes([b ^ key_bytes[i % len(key_bytes)] for i, b in enumerate(data)])
            encrypted = base64.urlsafe_b64encode(encrypted)
        
        # 返回 salt + encrypted
        return base64.urlsafe_b64encode(salt) + b':' + encrypted
    
    @staticmethod
    def decrypt(data: bytes, password: str) -> bytes:
        """解密数据"""
        try:
            parts = data.split(b':')
            if len(parts) != 2:
                raise ValueError("无效的加密数据格式")
            
            salt = base64.urlsafe_b64decode(parts[0])
            encrypted = parts[1]
            key = BackupCrypto._derive_key(password, salt)
            
            if HAS_CRYPTO:
                f = Fernet(key)
                return f.decrypt(encrypted)
            else:
                key_bytes = base64.urlsafe_b64decode(key)
                encrypted_bytes = base64.urlsafe_b64decode(encrypted)
                return bytes([b ^ key_bytes[i % len(key_bytes)] for i, b in enumerate(encrypted_bytes)])
        except Exception as e:
            raise ValueError(f"解密失败: {e}")


def center_window(window, parent=None):
    window.update_idletasks()
    w, h = window.winfo_width(), window.winfo_height()
    if parent:
        x = parent.winfo_x() + (parent.winfo_width() - w) // 2
        y = parent.winfo_y() + (parent.winfo_height() - h) // 2
    else:
        x, y = (window.winfo_screenwidth() - w) // 2, (window.winfo_screenheight() - h) // 2
    window.geometry(f"{w}x{h}+{x}+{y}")


def get_reader(browser: str, profile: str = ""):
    if browser == "chrome":
        return ChromeExtensionReader(profile=profile or None)
    return EdgeExtensionReader(profile=profile or None)


class LogManager:
    def __init__(self, log_dir: str = "./logs"):
        self.log_dir = Path(log_dir)
        self.log_dir.mkdir(parents=True, exist_ok=True)
        self.log_file = self.log_dir / f"updater_{datetime.now().strftime('%Y%m')}.log"
        self.stats_file = self.log_dir / "stats.json"
        self._stats = self._load_stats()
    
    def _load_stats(self):
        if self.stats_file.exists():
            try: return json.load(open(self.stats_file, "r", encoding="utf-8"))
            except: pass
        return {"total_checks": 0, "total_updates": 0, "extensions": {}}
    
    def _save_stats(self):
        json.dump(self._stats, open(self.stats_file, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    
    def log(self, msg: str):
        with open(self.log_file, "a", encoding="utf-8") as f:
            f.write(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] {msg}\n")
    
    def record_check(self, name, local, remote):
        self._stats["total_checks"] += 1
        if name not in self._stats["extensions"]:
            self._stats["extensions"][name] = {"checks": 0, "updates": 0}
        self._stats["extensions"][name]["checks"] += 1
        self._save_stats()
        # 同时写入日志
        status = "最新" if local == remote else f"{local} -> {remote}"
        self.log(f"检查 {name}: {status}")
    
    def record_update(self, name, version):
        """记录更新操作"""
        if name not in self._stats["extensions"]:
            self._stats["extensions"][name] = {"checks": 0, "updates": 0}
        self._stats["extensions"][name]["updates"] += 1
        self._stats["total_updates"] = self._stats.get("total_updates", 0) + 1
        self._save_stats()
        self.log(f"更新 {name}: 已更新到 {version}")
    
    def get_stats(self): return self._stats.copy()
    def get_logs(self, n=100):
        if not self.log_file.exists(): return "暂无日志"
        return "".join(open(self.log_file, "r", encoding="utf-8").readlines()[-n:])


class WebDAVClient:
    """WebDAV 客户端，支持 Basic 和 Digest 认证"""
    BACKUP_DIR = "browser_updater_backups"
    
    def __init__(self, url, username, password, timeout=30):
        self.url = url.rstrip("/")
        self.username = username
        self.password = password
        self.timeout = timeout
        self.session = requests.Session()
    
    def _get_auth(self, use_digest=False):
        """获取认证对象"""
        if use_digest:
            return HTTPDigestAuth(self.username, self.password)
        return HTTPBasicAuth(self.username, self.password)
    
    def _request(self, method, path="", data=None, headers=None, try_digest=True):
        """发送请求，自动处理认证方式"""
        url = f"{self.url}/{path}" if path else self.url
        
        # 先尝试 Basic 认证
        try:
            resp = self.session.request(
                method, url, data=data, headers=headers,
                auth=self._get_auth(use_digest=False),
                timeout=self.timeout
            )
            if resp.status_code != 401:
                resp.raise_for_status()
                return resp
        except requests.exceptions.HTTPError as e:
            if resp.status_code != 401:
                raise
        
        # Basic 失败，尝试 Digest 认证
        if try_digest:
            resp = self.session.request(
                method, url, data=data, headers=headers,
                auth=self._get_auth(use_digest=True),
                timeout=self.timeout
            )
            resp.raise_for_status()
            return resp
        
        raise Exception(f"认证失败 (HTTP {resp.status_code})")
    
    def test_connection(self):
        """测试连接，返回 (success, message)"""
        try:
            resp = self._request("PROPFIND", headers={"Depth": "0"})
            return True, f"连接成功 (HTTP {resp.status_code})"
        except requests.exceptions.HTTPError as e:
            return False, f"HTTP {e.response.status_code}: {e.response.reason}"
        except requests.exceptions.ConnectionError:
            return False, "无法连接到服务器"
        except requests.exceptions.Timeout:
            return False, "连接超时"
        except Exception as e:
            return False, str(e)
    
    def ensure_backup_dir(self):
        """确保备份目录存在"""
        try:
            self._request("MKCOL", self.BACKUP_DIR)
        except requests.exceptions.HTTPError as e:
            # 405 表示目录已存在，忽略
            if e.response.status_code not in (405, 409):
                raise
    
    def list_backups(self):
        """列出备份目录中的文件"""
        try:
            resp = self._request("PROPFIND", self.BACKUP_DIR, headers={"Depth": "1"})
            # 解析 XML 响应获取文件列表
            import re
            files = []
            # 简单解析 href 标签
            for match in re.finditer(r'<[^>]*href[^>]*>([^<]+)</[^>]*href>', resp.text, re.IGNORECASE):
                href = match.group(1)
                # 支持 .json 和 .enc 文件
                if href.endswith('.json') or href.endswith('.enc'):
                    # 提取文件名
                    filename = href.rstrip('/').split('/')[-1]
                    if filename:
                        files.append(filename)
            return sorted(files, reverse=True)  # 最新的在前
        except Exception:
            return []
    
    def upload(self, path, data):
        """上传文件"""
        self._request("PUT", path, data=data)
    
    def download(self, path):
        """下载文件"""
        resp = self._request("GET", path)
        return resp.content
    
    def backup_to_dir(self, filename, data):
        """备份到备份目录"""
        self.ensure_backup_dir()
        self.upload(f"{self.BACKUP_DIR}/{filename}", data)
    
    def download_from_dir(self, filename):
        """从备份目录下载"""
        return self.download(f"{self.BACKUP_DIR}/{filename}")


class ExtensionDialog(tk.Toplevel):
    def __init__(self, parent, ext: Optional[ExtensionConfig] = None):
        super().__init__(parent)
        self.result = None
        self.title("编辑插件" if ext else "添加插件")
        self.geometry("550x380")
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()
        
        frame = ttk.Frame(self, padding=20)
        frame.pack(fill=tk.BOTH, expand=True)
        
        self.vars = [tk.StringVar() for _ in range(4)]
        self.browser_var = tk.StringVar(value="chrome")
        self.custom_path_var = tk.StringVar()
        labels = ["插件名称:", "插件 ID:", "GitHub 仓库:", "资源模式:"]
        
        for i, lbl in enumerate(labels):
            ttk.Label(frame, text=lbl).grid(row=i, column=0, sticky=tk.W, pady=4)
            ttk.Entry(frame, textvariable=self.vars[i], width=40).grid(row=i, column=1, pady=4)
        
        ttk.Label(frame, text="浏览器:").grid(row=4, column=0, sticky=tk.W, pady=4)
        ttk.Combobox(frame, textvariable=self.browser_var, values=["chrome", "edge"], 
                     state="readonly", width=37).grid(row=4, column=1, pady=4)
        
        # 自定义路径（用于解压缩加载的扩展）
        ttk.Label(frame, text="自定义路径:").grid(row=5, column=0, sticky=tk.W, pady=4)
        path_frame = ttk.Frame(frame)
        path_frame.grid(row=5, column=1, pady=4, sticky=tk.W)
        ttk.Entry(path_frame, textvariable=self.custom_path_var, width=32).pack(side=tk.LEFT)
        ttk.Button(path_frame, text="浏览", width=6,
                   command=self._browse_path).pack(side=tk.LEFT, padx=5)
        
        ttk.Label(frame, text="(可选，用于解压缩加载的扩展，留空则使用默认位置)", 
                  font=("", 8)).grid(row=6, column=0, columnspan=2, sticky=tk.W)
        
        btn = ttk.Frame(frame)
        btn.grid(row=7, column=0, columnspan=2, pady=15)
        ttk.Button(btn, text="确定", command=self._ok, width=10).pack(side=tk.LEFT, padx=10)
        ttk.Button(btn, text="取消", command=self.destroy, width=10).pack(side=tk.LEFT)
        
        if ext:
            self.vars[0].set(ext.name)
            self.vars[1].set(ext.extension_id)
            self.vars[2].set(ext.github_repo)
            self.vars[3].set(ext.asset_pattern)
            self.browser_var.set(ext.browser)
            self.custom_path_var.set(ext.custom_path)
        else:
            self.vars[3].set("*.zip")
        center_window(self, parent)
        self.wait_window()
    
    def _browse_path(self):
        path = filedialog.askdirectory()
        if path:
            self.custom_path_var.set(path)
    
    def _ok(self):
        vals = [v.get().strip() for v in self.vars]
        if not all(vals):
            messagebox.showerror("错误", "请填写所有必填字段", parent=self)
            return
        self.result = ExtensionConfig(name=vals[0], extension_id=vals[1], github_repo=vals[2],
                                       asset_pattern=vals[3], browser=self.browser_var.get(),
                                       custom_path=self.custom_path_var.get().strip())
        self.destroy()


class SettingsDialog(tk.Toplevel):
    def __init__(self, parent, settings: Settings):
        super().__init__(parent)
        self.result = None
        self.title("全局设置")
        self.geometry("480x450")
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()
        
        notebook = ttk.Notebook(self)
        notebook.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        # 基本设置
        basic = ttk.Frame(notebook, padding=15)
        notebook.add(basic, text="基本设置")
        
        ttk.Label(basic, text="下载目录:").grid(row=0, column=0, sticky=tk.W, pady=8)
        self.dir_var = tk.StringVar(value=settings.download_dir)
        df = ttk.Frame(basic)
        df.grid(row=0, column=1, pady=8, sticky=tk.W)
        ttk.Entry(df, textvariable=self.dir_var, width=22).pack(side=tk.LEFT)
        ttk.Button(df, text="浏览", width=6, 
                   command=lambda: self.dir_var.set(filedialog.askdirectory() or self.dir_var.get())).pack(side=tk.LEFT, padx=5)
        
        ttk.Label(basic, text="GitHub Token:").grid(row=1, column=0, sticky=tk.W, pady=8)
        self.token_var = tk.StringVar(value=settings.github_token)
        ttk.Entry(basic, textvariable=self.token_var, width=32, show="*").grid(row=1, column=1, pady=8, sticky=tk.W)
        
        ttk.Label(basic, text="检查间隔(小时):").grid(row=2, column=0, sticky=tk.W, pady=8)
        self.interval_var = tk.StringVar(value=str(settings.check_interval_hours))
        ttk.Spinbox(basic, textvariable=self.interval_var, from_=1, to=168, width=10).grid(row=2, column=1, sticky=tk.W, pady=8)
        
        self.auto_var = tk.BooleanVar(value=settings.auto_install)
        ttk.Checkbutton(basic, text="下载后自动安装", variable=self.auto_var).grid(row=3, column=1, sticky=tk.W, pady=8)
        
        # 网络设置
        net = ttk.Frame(notebook, padding=15)
        notebook.add(net, text="网络设置")
        
        ttk.Label(net, text="HTTP 代理:").grid(row=0, column=0, sticky=tk.W, pady=8)
        self.proxy_var = tk.StringVar(value=settings.proxy)
        ttk.Entry(net, textvariable=self.proxy_var, width=32).grid(row=0, column=1, pady=8, sticky=tk.W)
        ttk.Label(net, text="如: http://127.0.0.1:7890", font=("", 8)).grid(row=1, column=1, sticky=tk.W)
        
        ttk.Label(net, text="请求超时(秒):").grid(row=2, column=0, sticky=tk.W, pady=8)
        self.timeout_var = tk.StringVar(value=str(settings.timeout))
        ttk.Spinbox(net, textvariable=self.timeout_var, from_=5, to=120, width=10).grid(row=2, column=1, sticky=tk.W, pady=8)
        
        # 浏览器设置
        br = ttk.Frame(notebook, padding=15)
        notebook.add(br, text="浏览器")
        
        ttk.Label(br, text="Chrome Profile:").grid(row=0, column=0, sticky=tk.W, pady=8)
        self.chrome_var = tk.StringVar(value=settings.chrome_profile)
        cc = ttk.Combobox(br, textvariable=self.chrome_var, width=30)
        cc.grid(row=0, column=1, pady=8, sticky=tk.W)
        try: cc['values'] = [""] + ChromeExtensionReader().get_all_profiles()
        except: pass
        
        ttk.Label(br, text="Edge Profile:").grid(row=1, column=0, sticky=tk.W, pady=8)
        self.edge_var = tk.StringVar(value=settings.edge_profile)
        ec = ttk.Combobox(br, textvariable=self.edge_var, width=30)
        ec.grid(row=1, column=1, pady=8, sticky=tk.W)
        try: ec['values'] = [""] + EdgeExtensionReader().get_all_profiles()
        except: pass
        
        ttk.Label(br, text="留空将自动搜索插件目录", font=("", 8)).grid(row=2, column=0, columnspan=2, pady=10)
        
        # 云同步设置
        cloud = ttk.Frame(notebook, padding=15)
        notebook.add(cloud, text="云同步")
        
        ttk.Label(cloud, text="WebDAV 服务器:").grid(row=0, column=0, sticky=tk.W, pady=8)
        self.webdav_url_var = tk.StringVar(value=settings.webdav_url)
        ttk.Entry(cloud, textvariable=self.webdav_url_var, width=32).grid(row=0, column=1, pady=8, sticky=tk.W)
        
        ttk.Label(cloud, text="用户名:").grid(row=1, column=0, sticky=tk.W, pady=8)
        self.webdav_user_var = tk.StringVar(value=settings.webdav_username)
        ttk.Entry(cloud, textvariable=self.webdav_user_var, width=32).grid(row=1, column=1, pady=8, sticky=tk.W)
        
        ttk.Label(cloud, text="密码:").grid(row=2, column=0, sticky=tk.W, pady=8)
        self.webdav_pass_var = tk.StringVar(value=settings.webdav_password)
        ttk.Entry(cloud, textvariable=self.webdav_pass_var, width=32, show="*").grid(row=2, column=1, pady=8, sticky=tk.W)
        
        test_frame = ttk.Frame(cloud)
        test_frame.grid(row=3, column=0, columnspan=2, pady=10)
        ttk.Button(test_frame, text="测试连接", command=self._test_webdav, width=12).pack(side=tk.LEFT)
        self.webdav_status_var = tk.StringVar(value="")
        ttk.Label(test_frame, textvariable=self.webdav_status_var, font=("", 8)).pack(side=tk.LEFT, padx=10)
        
        ttk.Label(cloud, text="配置后可在文件菜单中进行备份/恢复", font=("", 8)).grid(row=4, column=0, columnspan=2, pady=5)
        
        btn = ttk.Frame(self)
        btn.pack(pady=10)
        ttk.Button(btn, text="确定", command=self._ok, width=10).pack(side=tk.LEFT, padx=10)
        ttk.Button(btn, text="取消", command=self.destroy, width=10).pack(side=tk.LEFT)
        center_window(self, parent)
        self.wait_window()
    
    def _test_webdav(self):
        url = self.webdav_url_var.get().strip()
        if not url:
            self.webdav_status_var.set("请输入服务器地址")
            return
        self.webdav_status_var.set("测试中...")
        self.update()
        try:
            client = WebDAVClient(url, self.webdav_user_var.get(), self.webdav_pass_var.get())
            success, msg = client.test_connection()
            self.webdav_status_var.set("✓ " + msg if success else "✗ " + msg[:30])
        except Exception as e:
            self.webdav_status_var.set(f"✗ {str(e)[:30]}")
    
    def _ok(self):
        try:
            interval = int(self.interval_var.get())
            timeout = int(self.timeout_var.get())
            if interval < 1 or timeout < 1: raise ValueError()
        except:
            messagebox.showerror("错误", "间隔和超时必须是正整数", parent=self)
            return
        self.result = Settings(
            download_dir=self.dir_var.get() or "./downloads",
            github_token=self.token_var.get(),
            check_interval_hours=interval,
            auto_install=self.auto_var.get(),
            proxy=self.proxy_var.get(),
            timeout=timeout,
            chrome_profile=self.chrome_var.get(),
            edge_profile=self.edge_var.get(),
            webdav_url=self.webdav_url_var.get().strip(),
            webdav_username=self.webdav_user_var.get(),
            webdav_password=self.webdav_pass_var.get()
        )
        self.destroy()


class StatsDialog(tk.Toplevel):
    def __init__(self, parent, stats):
        super().__init__(parent)
        self.title("统计信息")
        self.geometry("400x300")
        self.transient(parent)
        self.grab_set()
        
        frame = ttk.Frame(self, padding=20)
        frame.pack(fill=tk.BOTH, expand=True)
        
        ttk.Label(frame, text="使用统计", font=("", 14, "bold")).pack(anchor=tk.W)
        ttk.Separator(frame, orient=tk.HORIZONTAL).pack(fill=tk.X, pady=10)
        
        total_checks = stats.get('total_checks', 0)
        total_updates = stats.get('total_updates', 0)
        ttk.Label(frame, text=f"总检查次数: {total_checks}").pack(anchor=tk.W, pady=2)
        ttk.Label(frame, text=f"总更新次数: {total_updates}").pack(anchor=tk.W, pady=2)
        
        exts = stats.get("extensions", {})
        if exts:
            ttk.Label(frame, text="\n各插件统计:", font=("", 10, "bold")).pack(anchor=tk.W, pady=5)
            for name, data in exts.items():
                c = data.get('checks', 0)
                u = data.get('updates', 0)
                ttk.Label(frame, text=f"  {name}: 检查 {c} 次, 更新 {u} 次").pack(anchor=tk.W)
        
        ttk.Button(frame, text="关闭", command=self.destroy, width=10).pack(pady=15)
        center_window(self, parent)


class LogDialog(tk.Toplevel):
    def __init__(self, parent, logs):
        super().__init__(parent)
        self.title("运行日志")
        self.geometry("600x400")
        self.transient(parent)
        
        frame = ttk.Frame(self, padding=10)
        frame.pack(fill=tk.BOTH, expand=True)
        
        text = scrolledtext.ScrolledText(frame, wrap=tk.WORD, font=("Consolas", 9))
        text.pack(fill=tk.BOTH, expand=True)
        text.insert(tk.END, logs)
        text.config(state=tk.DISABLED)
        
        ttk.Button(frame, text="关闭", command=self.destroy).pack(pady=10)
        center_window(self, parent)


class RestoreDialog(tk.Toplevel):
    """从 WebDAV 恢复备份的选择对话框"""
    def __init__(self, parent, client, backups, on_restore):
        super().__init__(parent)
        self.client = client
        self.on_restore = on_restore
        self.title("选择备份文件")
        self.geometry("400x350")
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()
        
        frame = ttk.Frame(self, padding=15)
        frame.pack(fill=tk.BOTH, expand=True)
        
        ttk.Label(frame, text="选择要恢复的备份:", font=("", 10)).pack(anchor=tk.W, pady=5)
        
        # 备份列表
        list_frame = ttk.Frame(frame)
        list_frame.pack(fill=tk.BOTH, expand=True, pady=5)
        
        scrollbar = ttk.Scrollbar(list_frame)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        self.listbox = tk.Listbox(list_frame, yscrollcommand=scrollbar.set, font=("Consolas", 9))
        self.listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.config(command=self.listbox.yview)
        
        for backup in backups:
            self.listbox.insert(tk.END, backup)
        
        if backups:
            self.listbox.selection_set(0)
        
        self.listbox.bind("<Double-1>", lambda e: self._restore())
        
        btn_frame = ttk.Frame(frame)
        btn_frame.pack(pady=10)
        ttk.Button(btn_frame, text="恢复", command=self._restore, width=10).pack(side=tk.LEFT, padx=5)
        ttk.Button(btn_frame, text="取消", command=self.destroy, width=10).pack(side=tk.LEFT, padx=5)
        
        center_window(self, parent)
    
    def _restore(self):
        sel = self.listbox.curselection()
        if not sel:
            messagebox.showwarning("提示", "请选择一个备份文件", parent=self)
            return
        filename = self.listbox.get(sel[0])
        self.destroy()
        self.on_restore(self.client, filename)


class BackgroundTaskDialog(tk.Toplevel):
    """后台任务管理对话框"""
    def __init__(self, parent, config_path: str, interval_hours: int):
        super().__init__(parent)
        self.config_path = config_path
        self.interval_hours = interval_hours
        self.title("后台任务管理")
        self.geometry("450x320")
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()
        
        frame = ttk.Frame(self, padding=20)
        frame.pack(fill=tk.BOTH, expand=True)
        
        ttk.Label(frame, text="后台自动更新", font=("", 12, "bold")).pack(anchor=tk.W)
        ttk.Label(frame, text="使用 Windows 任务计划程序在后台定时检查更新", 
                  font=("", 9)).pack(anchor=tk.W, pady=(0, 15))
        
        # 状态信息
        self.status_frame = ttk.LabelFrame(frame, text="当前状态", padding=10)
        self.status_frame.pack(fill=tk.X, pady=10)
        
        self.status_var = tk.StringVar()
        self.next_run_var = tk.StringVar()
        ttk.Label(self.status_frame, textvariable=self.status_var).pack(anchor=tk.W)
        ttk.Label(self.status_frame, textvariable=self.next_run_var).pack(anchor=tk.W)
        
        # 间隔设置
        interval_frame = ttk.Frame(frame)
        interval_frame.pack(fill=tk.X, pady=10)
        ttk.Label(interval_frame, text="检查间隔:").pack(side=tk.LEFT)
        self.interval_var = tk.StringVar(value=str(interval_hours))
        ttk.Spinbox(interval_frame, textvariable=self.interval_var, from_=1, to=168, 
                    width=5).pack(side=tk.LEFT, padx=5)
        ttk.Label(interval_frame, text="小时").pack(side=tk.LEFT)
        
        # 按钮
        btn_frame = ttk.Frame(frame)
        btn_frame.pack(fill=tk.X, pady=20)
        
        self.enable_btn = ttk.Button(btn_frame, text="启用", command=self._enable, width=10)
        self.enable_btn.pack(side=tk.LEFT, padx=5)
        
        self.disable_btn = ttk.Button(btn_frame, text="禁用", command=self._disable, width=10)
        self.disable_btn.pack(side=tk.LEFT, padx=5)
        
        ttk.Button(btn_frame, text="立即运行", command=self._run_now, width=10).pack(side=tk.LEFT, padx=5)
        ttk.Button(btn_frame, text="关闭", command=self.destroy, width=10).pack(side=tk.LEFT, padx=5)
        
        self._refresh_status()
        center_window(self, parent)
    
    def _refresh_status(self):
        """刷新状态显示"""
        info = TaskScheduler.get_task_info()
        if info.get("exists"):
            self.status_var.set("✓ 后台任务已启用")
            next_run = info.get("next_run", "未知")
            self.next_run_var.set(f"下次运行: {next_run}")
            self.enable_btn.config(text="更新设置")
        else:
            self.status_var.set("✗ 后台任务未启用")
            self.next_run_var.set("")
            self.enable_btn.config(text="启用")
    
    def _enable(self):
        """启用后台任务"""
        try:
            interval = int(self.interval_var.get())
            if interval < 1:
                raise ValueError()
        except:
            messagebox.showerror("错误", "间隔必须是正整数", parent=self)
            return
        
        success, msg = TaskScheduler.create_task(interval, self.config_path)
        if success:
            messagebox.showinfo("成功", msg, parent=self)
        else:
            messagebox.showerror("错误", msg, parent=self)
        self._refresh_status()
    
    def _disable(self):
        """禁用后台任务"""
        if messagebox.askyesno("确认", "确定要禁用后台自动更新吗？", parent=self):
            success, msg = TaskScheduler.delete_task()
            if success:
                messagebox.showinfo("成功", msg, parent=self)
            else:
                messagebox.showerror("错误", msg, parent=self)
            self._refresh_status()
    
    def _run_now(self):
        """立即运行"""
        success, msg = TaskScheduler.run_task_now()
        if success:
            messagebox.showinfo("成功", msg, parent=self)
        else:
            messagebox.showerror("错误", msg, parent=self)


class VersionCheckDialog(tk.Toplevel):
    def __init__(self, parent, ext: ExtensionConfig, settings: Settings, log_mgr: LogManager = None):
        super().__init__(parent)
        self.title(f"检查版本 - {ext.name}")
        self.geometry("500x260")
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()
        
        self.ext = ext
        self.settings = settings
        self.log_mgr = log_mgr
        self._cancelled = False
        
        frame = ttk.Frame(self, padding=20)
        frame.pack(fill=tk.BOTH, expand=True)
        
        self.status_var = tk.StringVar(value=f"正在获取版本信息... (超时: {settings.timeout}秒)")
        ttk.Label(frame, textvariable=self.status_var, wraplength=450).pack(pady=10)
        
        self.progress = ttk.Progressbar(frame, mode="indeterminate", length=400)
        self.progress.pack(pady=10)
        self.progress.start()
        
        self.result_frame = ttk.Frame(frame)
        self.local_var = tk.StringVar()
        self.remote_var = tk.StringVar()
        
        ttk.Label(self.result_frame, text="本地版本:").grid(row=0, column=0, sticky=tk.W, pady=2)
        ttk.Label(self.result_frame, textvariable=self.local_var, font=("", 10, "bold")).grid(row=0, column=1, sticky=tk.W, padx=10)
        ttk.Label(self.result_frame, text="远程版本:").grid(row=1, column=0, sticky=tk.W, pady=2)
        ttk.Label(self.result_frame, textvariable=self.remote_var, font=("", 10, "bold")).grid(row=1, column=1, sticky=tk.W, padx=10)
        
        # 可复制的路径输入框
        ttk.Label(self.result_frame, text="插件路径:").grid(row=2, column=0, sticky=tk.W, pady=2)
        self.path_entry = ttk.Entry(self.result_frame, width=45, state="readonly")
        self.path_entry.grid(row=2, column=1, sticky=tk.W, padx=10, pady=2)
        
        self.btn = ttk.Button(frame, text="取消", command=self._cancel)
        self.btn.pack(pady=10)
        
        center_window(self, parent)
        self.protocol("WM_DELETE_WINDOW", self._cancel)
        threading.Thread(target=self._check, daemon=True).start()
    
    def _cancel(self):
        self._cancelled = True
        self.destroy()
    
    def _check(self):
        try:
            # 优先使用自定义路径
            if self.ext.custom_path:
                ext_path = self.ext.custom_path
                # 从自定义路径读取 manifest.json 获取版本
                manifest_path = Path(ext_path) / "manifest.json"
                if manifest_path.exists():
                    import json
                    with open(manifest_path, "r", encoding="utf-8") as f:
                        manifest = json.load(f)
                    local = manifest.get("version", "未知")
                else:
                    local = "未找到 manifest.json"
            else:
                profile = self.settings.chrome_profile if self.ext.browser == "chrome" else self.settings.edge_profile
                reader = get_reader(self.ext.browser, profile)
                local = reader.get_extension_version(self.ext.extension_id) or "未安装"
                ext_path = str(reader.extensions_dir / self.ext.extension_id)
            
            if self._cancelled: return
            
            client = GitHubClient(github_token=self.settings.github_token, timeout=self.settings.timeout)
            release = client.get_latest_release(self.ext.github_repo)
            remote = release.tag_name.lstrip("vV")
            
            if self._cancelled: return
            
            # 记录日志
            if self.log_mgr:
                self.log_mgr.record_check(self.ext.name, local, remote)
            
            self.after(0, lambda: self._show_result(local, remote, ext_path))
        except Exception as e:
            if not self._cancelled:
                if self.log_mgr:
                    self.log_mgr.log(f"检查 {self.ext.name} 失败: {e}")
                self.after(0, lambda: self._show_error(str(e)))
    
    def _show_result(self, local, remote, path):
        self.progress.stop()
        self.progress.pack_forget()
        self.status_var.set("获取成功")
        self.local_var.set(local)
        self.remote_var.set(remote)
        # 设置可复制的路径
        self.path_entry.config(state="normal")
        self.path_entry.delete(0, tk.END)
        self.path_entry.insert(0, path)
        self.path_entry.config(state="readonly")
        self.result_frame.pack(pady=10)
        self.btn.config(text="关闭", command=self.destroy)
    
    def _show_error(self, msg):
        self.progress.stop()
        self.progress.pack_forget()
        self.status_var.set(f"获取失败: {msg}")
        self.btn.config(text="关闭", command=self.destroy)


class UpdateDialog(tk.Toplevel):
    """更新进度对话框"""
    def __init__(self, parent, extensions: list, settings: Settings, log_mgr: LogManager, on_complete=None):
        super().__init__(parent)
        self.title("更新扩展")
        self.geometry("550x400")
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()
        
        self.extensions = extensions
        self.settings = settings
        self.log_mgr = log_mgr
        self.on_complete = on_complete  # 完成后的回调
        self._cancelled = False
        self.results = []
        
        frame = ttk.Frame(self, padding=15)
        frame.pack(fill=tk.BOTH, expand=True)
        
        self.status_var = tk.StringVar(value="准备更新...")
        ttk.Label(frame, textvariable=self.status_var, font=("", 10)).pack(anchor=tk.W, pady=5)
        
        self.progress = ttk.Progressbar(frame, mode="determinate", length=500)
        self.progress.pack(pady=10, fill=tk.X)
        
        # 日志区域
        ttk.Label(frame, text="更新日志:").pack(anchor=tk.W)
        self.log_text = scrolledtext.ScrolledText(frame, height=12, font=("Consolas", 9))
        self.log_text.pack(fill=tk.BOTH, expand=True, pady=5)
        
        btn_frame = ttk.Frame(frame)
        btn_frame.pack(pady=10)
        self.btn = ttk.Button(btn_frame, text="取消", command=self._cancel, width=10)
        self.btn.pack()
        
        center_window(self, parent)
        self.protocol("WM_DELETE_WINDOW", self._cancel)
        threading.Thread(target=self._update_all, daemon=True).start()
    
    def _log(self, msg):
        self.after(0, lambda: self._append_log(msg))
    
    def _append_log(self, msg):
        self.log_text.insert(tk.END, msg + "\n")
        self.log_text.see(tk.END)
    
    def _cancel(self):
        self._cancelled = True
        self.destroy()
    
    def _update_all(self):
        from .main import ExtensionUpdater
        from .updater import VersionComparator
        
        total = len(self.extensions)
        updated = 0
        failed = 0
        skipped = 0
        updated_names = []
        failed_names = []
        
        try:
            updater = ExtensionUpdater(self.settings)
        except Exception as e:
            self._log(f"初始化失败: {e}")
            self.after(0, lambda: self._finish(0, 0, total, [], []))
            return
        
        for i, ext in enumerate(self.extensions):
            if self._cancelled:
                break
            
            self.after(0, lambda n=ext.name: self.status_var.set(f"正在处理: {n}"))
            self.after(0, lambda v=(i+1)*100//total: self.progress.configure(value=v))
            
            self._log(f"\n[{i+1}/{total}] {ext.name}")
            
            try:
                # 获取本地版本
                if ext.custom_path:
                    manifest_path = Path(ext.custom_path) / "manifest.json"
                    if manifest_path.exists():
                        with open(manifest_path, "r", encoding="utf-8") as f:
                            local_ver = json.load(f).get("version")
                    else:
                        local_ver = None
                else:
                    profile = self.settings.chrome_profile if ext.browser == "chrome" else self.settings.edge_profile
                    reader = get_reader(ext.browser, profile)
                    local_ver = reader.get_extension_version(ext.extension_id)
                
                # 获取远程版本
                client = GitHubClient(github_token=self.settings.github_token, timeout=self.settings.timeout)
                release = client.get_latest_release(ext.github_repo)
                remote_ver = release.tag_name.lstrip("vV")
                
                self._log(f"  本地: {local_ver or '未安装'}, 远程: {remote_ver}")
                
                # 比较版本
                needs_update = False
                if local_ver is None:
                    needs_update = True
                else:
                    try:
                        needs_update = VersionComparator.needs_update(local_ver, remote_ver)
                    except:
                        needs_update = local_ver != remote_ver
                
                if not needs_update:
                    self._log(f"  ✓ 已是最新版本")
                    skipped += 1
                    continue
                
                # 查找资源文件
                asset = client.find_matching_asset(release, ext.asset_pattern)
                if not asset:
                    self._log(f"  ✗ 未找到匹配的资源文件: {ext.asset_pattern}")
                    failed += 1
                    failed_names.append(ext.name)
                    continue
                
                self._log(f"  下载: {asset.name}")
                
                # 下载
                download_dir = Path(self.settings.download_dir)
                download_dir.mkdir(parents=True, exist_ok=True)
                dest_path = download_dir / asset.name
                
                downloaded = updater.downloader.download(
                    url=asset.browser_download_url,
                    dest_path=dest_path,
                    expected_size=asset.size
                )
                
                self._log(f"  已下载到: {downloaded}")
                
                # 安装（如果有自定义路径）
                if ext.custom_path and self.settings.auto_install:
                    self._log(f"  安装到: {ext.custom_path}")
                    updater.installer.install_extension(
                        zip_path=downloaded,
                        extension_dir=Path(ext.custom_path),
                        version=remote_ver
                    )
                    self._log(f"  ✓ 安装完成")
                    self.log_mgr.record_update(ext.name, remote_ver)
                    # 删除下载的压缩包
                    try:
                        downloaded.unlink()
                        self._log(f"  ✓ 已清理临时文件")
                    except Exception as del_err:
                        self._log(f"  ⚠ 清理临时文件失败: {del_err}")
                else:
                    self._log(f"  ✓ 下载完成，请手动安装")
                    self.log_mgr.log(f"下载 {ext.name}: {remote_ver} (需手动安装)")
                
                updated += 1
                updated_names.append(ext.name)
                
            except Exception as e:
                self._log(f"  ✗ 错误: {e}")
                self.log_mgr.log(f"更新 {ext.name} 失败: {e}")
                failed += 1
                failed_names.append(ext.name)
        
        self.after(0, lambda: self._finish(updated, failed, skipped, updated_names, failed_names))
    
    def _finish(self, updated, failed, skipped, updated_names=None, failed_names=None):
        self.progress.configure(value=100)
        self.status_var.set(f"完成! 更新: {updated}, 失败: {failed}, 跳过: {skipped}")
        self.btn.config(text="关闭", command=self._close)
        self._log(f"\n===== 完成 =====")
        self._log(f"更新: {updated}, 失败: {failed}, 跳过: {skipped}")
        
        # 发送系统通知
        if updated_names or failed_names:
            notify_update_complete(updated_names or [], failed_names)
    
    def _close(self):
        if self.on_complete:
            self.on_complete()
        self.destroy()


class CheckAllDialog(tk.Toplevel):
    """检查所有扩展版本的对话框"""
    def __init__(self, parent, extensions: list, settings: Settings, log_mgr: LogManager, on_complete=None):
        super().__init__(parent)
        self.title("检查所有版本")
        self.geometry("600x450")
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()
        
        self.extensions = extensions
        self.settings = settings
        self.log_mgr = log_mgr
        self.on_complete = on_complete
        self._cancelled = False
        self.remote_versions = {}  # 存储远程版本信息
        
        frame = ttk.Frame(self, padding=15)
        frame.pack(fill=tk.BOTH, expand=True)
        
        self.status_var = tk.StringVar(value="正在检查版本...")
        ttk.Label(frame, textvariable=self.status_var, font=("", 10)).pack(anchor=tk.W, pady=5)
        
        self.progress = ttk.Progressbar(frame, mode="determinate", length=550)
        self.progress.pack(pady=10, fill=tk.X)
        
        # 结果列表
        cols = ("name", "local", "remote", "status")
        self.tree = ttk.Treeview(frame, columns=cols, show="headings", height=12)
        self.tree.heading("name", text="插件名称")
        self.tree.heading("local", text="本地版本")
        self.tree.heading("remote", text="远程版本")
        self.tree.heading("status", text="状态")
        self.tree.column("name", width=150, anchor=tk.CENTER)
        self.tree.column("local", width=100, anchor=tk.CENTER)
        self.tree.column("remote", width=100, anchor=tk.CENTER)
        self.tree.column("status", width=180, anchor=tk.CENTER)
        
        scrollbar = ttk.Scrollbar(frame, orient=tk.VERTICAL, command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)
        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        btn_frame = ttk.Frame(self)
        btn_frame.pack(pady=10)
        self.btn = ttk.Button(btn_frame, text="取消", command=self._cancel, width=10)
        self.btn.pack()
        
        center_window(self, parent)
        self.protocol("WM_DELETE_WINDOW", self._cancel)
        threading.Thread(target=self._check_all, daemon=True).start()
    
    def _cancel(self):
        self._cancelled = True
        self.destroy()
    
    def _check_all(self):
        from .updater import VersionComparator
        
        total = len(self.extensions)
        needs_update = 0
        up_to_date = 0
        errors = 0
        update_names = []  # 跟踪需要更新的扩展名称
        
        for i, ext in enumerate(self.extensions):
            if self._cancelled:
                break
            
            self.after(0, lambda n=ext.name: self.status_var.set(f"正在检查: {n}"))
            self.after(0, lambda v=(i+1)*100//total: self.progress.configure(value=v))
            
            try:
                # 获取本地版本
                if ext.custom_path:
                    manifest_path = Path(ext.custom_path) / "manifest.json"
                    if manifest_path.exists():
                        with open(manifest_path, "r", encoding="utf-8") as f:
                            local_ver = json.load(f).get("version", "未知")
                    else:
                        local_ver = "路径无效"
                else:
                    profile = self.settings.chrome_profile if ext.browser == "chrome" else self.settings.edge_profile
                    reader = get_reader(ext.browser, profile)
                    local_ver = reader.get_extension_version(ext.extension_id) or "未安装"
                
                # 获取远程版本
                client = GitHubClient(github_token=self.settings.github_token, timeout=self.settings.timeout)
                release = client.get_latest_release(ext.github_repo)
                remote_ver = release.tag_name.lstrip("vV")
                
                # 保存远程版本信息
                self.remote_versions[ext.name] = remote_ver
                
                # 比较版本
                status = "✓ 最新"
                if local_ver in ("未安装", "路径无效", "未知"):
                    status = "⚠ 需要安装"
                    needs_update += 1
                    update_names.append(ext.name)
                else:
                    try:
                        if VersionComparator.needs_update(local_ver, remote_ver):
                            status = "↑ 可更新"
                            needs_update += 1
                            update_names.append(ext.name)
                        else:
                            up_to_date += 1
                    except:
                        if local_ver != remote_ver:
                            status = "↑ 可更新"
                            needs_update += 1
                            update_names.append(ext.name)
                        else:
                            up_to_date += 1
                
                self.after(0, lambda n=ext.name, l=local_ver, r=remote_ver, s=status: 
                           self.tree.insert("", tk.END, values=(n, l, r, s)))
                
                self.log_mgr.record_check(ext.name, local_ver, remote_ver)
                
            except Exception as e:
                errors += 1
                self.remote_versions[ext.name] = "错误"
                self.after(0, lambda n=ext.name, err=str(e): 
                           self.tree.insert("", tk.END, values=(n, "-", "-", f"✗ {err[:30]}")))
        
        self.after(0, lambda: self._finish(needs_update, up_to_date, errors, update_names))
    
    def _finish(self, needs_update, up_to_date, errors, update_names=None):
        self.progress.configure(value=100)
        self.status_var.set(f"完成! 可更新: {needs_update}, 最新: {up_to_date}, 错误: {errors}")
        self.btn.config(text="关闭", command=self.destroy)
        
        # 发送系统通知
        if update_names:
            notify_update_available(update_names)
        
        # 调用回调更新主界面
        if self.on_complete:
            self.on_complete(self.remote_versions)


class ConfigUI(tk.Tk):
    def __init__(self, config_path="config.json"):
        super().__init__()
        self.config_path = Path(config_path)
        self.app_config = Config()
        self.log_mgr = LogManager()
        
        self.title("浏览器插件更新器")
        self.geometry("750x500")
        self.minsize(650, 400)
        
        self._create_menu()
        self._create_toolbar()
        self._create_widgets()
        self._create_context_menu()
        self._load_config()
        
        self.update_idletasks()
        x = (self.winfo_screenwidth() - 750) // 2
        y = (self.winfo_screenheight() - 500) // 2
        self.geometry(f"750x500+{x}+{y}")
        
        # 启动后自动获取远程版本（后台线程）
        if self.app_config.extensions:
            self.after(500, self._auto_fetch_remote_versions)
    
    def _create_menu(self):
        menubar = tk.Menu(self)
        
        file_menu = tk.Menu(menubar, tearoff=0)
        file_menu.add_command(label="导入配置...", command=self._import_config)
        file_menu.add_command(label="导出配置...", command=self._export_config)
        file_menu.add_separator()
        file_menu.add_command(label="备份到云端", command=self._webdav_backup)
        file_menu.add_command(label="从云端恢复", command=self._webdav_restore)
        file_menu.add_separator()
        file_menu.add_command(label="退出", command=self.quit)
        menubar.add_cascade(label="文件", menu=file_menu)
        
        tools_menu = tk.Menu(menubar, tearoff=0)
        tools_menu.add_command(label="后台任务管理...", command=self._show_background_task)
        menubar.add_cascade(label="工具", menu=tools_menu)
        
        view_menu = tk.Menu(menubar, tearoff=0)
        view_menu.add_command(label="统计信息", command=self._show_stats)
        view_menu.add_command(label="查看日志", command=self._show_logs)
        menubar.add_cascade(label="查看", menu=view_menu)
        
        self.config(menu=menubar)
    
    def _create_toolbar(self):
        toolbar = ttk.Frame(self)
        toolbar.pack(fill=tk.X, padx=5, pady=5)
        
        ttk.Button(toolbar, text="设置", command=self._edit_settings, width=8).pack(side=tk.LEFT, padx=2)
        ttk.Button(toolbar, text="添加", command=self._add_extension, width=8).pack(side=tk.LEFT, padx=2)
        ttk.Button(toolbar, text="删除", command=self._delete_extension, width=8).pack(side=tk.LEFT, padx=2)
        ttk.Separator(toolbar, orient=tk.VERTICAL).pack(side=tk.LEFT, fill=tk.Y, padx=5)
        ttk.Button(toolbar, text="检查全部", command=self._check_all, width=10).pack(side=tk.LEFT, padx=2)
        ttk.Button(toolbar, text="更新", command=self._update_extension, width=8).pack(side=tk.LEFT, padx=2)
        ttk.Button(toolbar, text="全部更新", command=self._update_all, width=10).pack(side=tk.LEFT, padx=2)
        ttk.Separator(toolbar, orient=tk.VERTICAL).pack(side=tk.LEFT, fill=tk.Y, padx=5)
        ttk.Button(toolbar, text="保存", command=self._save_config, width=8).pack(side=tk.LEFT, padx=2)
        ttk.Button(toolbar, text="刷新", command=self._refresh_list, width=8).pack(side=tk.LEFT, padx=2)
    
    def _create_widgets(self):
        main = ttk.Frame(self, padding=5)
        main.pack(fill=tk.BOTH, expand=True)
        
        cols = ("name", "browser", "repo", "pattern", "local_ver", "remote_ver")
        self.tree = ttk.Treeview(main, columns=cols, show="headings", selectmode="browse")
        self.tree.heading("name", text="插件名称")
        self.tree.heading("browser", text="浏览器")
        self.tree.heading("repo", text="GitHub 仓库")
        self.tree.heading("pattern", text="资源模式")
        self.tree.heading("local_ver", text="本地版本")
        self.tree.heading("remote_ver", text="远程版本")
        
        self.tree.column("name", width=120, anchor=tk.CENTER)
        self.tree.column("browser", width=70, anchor=tk.CENTER)
        self.tree.column("repo", width=160, anchor=tk.CENTER)
        self.tree.column("pattern", width=80, anchor=tk.CENTER)
        self.tree.column("local_ver", width=80, anchor=tk.CENTER)
        self.tree.column("remote_ver", width=80, anchor=tk.CENTER)
        
        scrollbar = ttk.Scrollbar(main, orient=tk.VERTICAL, command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)
        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        self.tree.bind("<Double-1>", lambda e: self._edit_extension())
        
        self.status_var = tk.StringVar(value="就绪")
        ttk.Label(self, textvariable=self.status_var, relief=tk.SUNKEN, anchor=tk.W).pack(fill=tk.X, side=tk.BOTTOM)
    
    def _create_context_menu(self):
        self.ctx_menu = tk.Menu(self, tearoff=0)
        self.ctx_menu.add_command(label="编辑", command=self._edit_extension)
        self.ctx_menu.add_command(label="检查版本", command=self._test_extension)
        self.ctx_menu.add_command(label="更新此扩展", command=self._update_extension)
        self.ctx_menu.add_separator()
        self.ctx_menu.add_command(label="删除", command=self._delete_extension)
        self.tree.bind("<Button-3>", self._show_context_menu)
    
    def _show_context_menu(self, event):
        item = self.tree.identify_row(event.y)
        if item:
            self.tree.selection_set(item)
            self.ctx_menu.post(event.x_root, event.y_root)

    def _load_config(self):
        if self.config_path.exists():
            try:
                self.app_config = load_config(str(self.config_path))
                self._refresh_list()
                self.status_var.set(f"已加载: {self.config_path}")
            except Exception as e:
                messagebox.showerror("错误", f"加载失败: {e}")
                self.app_config = Config()
        else:
            self.app_config = Config()
            self.status_var.set("新配置 (未保存)")
    
    def _refresh_list(self):
        for item in self.tree.get_children():
            self.tree.delete(item)
        
        for i, ext in enumerate(self.app_config.extensions):
            try:
                # 优先使用自定义路径
                if ext.custom_path:
                    manifest_path = Path(ext.custom_path) / "manifest.json"
                    if manifest_path.exists():
                        with open(manifest_path, "r", encoding="utf-8") as f:
                            manifest = json.load(f)
                        local_ver = manifest.get("version", "未知")
                    else:
                        local_ver = "路径无效"
                else:
                    profile = self.app_config.settings.chrome_profile if ext.browser == "chrome" else self.app_config.settings.edge_profile
                    reader = get_reader(ext.browser, profile)
                    local_ver = reader.get_extension_version(ext.extension_id) or "未安装"
            except Exception:
                local_ver = "错误"
            
            # 远程版本默认显示为 "-"，点击"检查所有版本"时更新
            self.tree.insert("", tk.END, iid=str(i), values=(
                ext.name, ext.browser, ext.github_repo, ext.asset_pattern, local_ver, "-"
            ))
        self.status_var.set(f"已刷新 {len(self.app_config.extensions)} 个插件")
    
    def _update_remote_versions(self, remote_versions: dict):
        """更新主界面的远程版本列"""
        for i, ext in enumerate(self.app_config.extensions):
            item_id = str(i)
            if item_id in self.tree.get_children():
                current_values = list(self.tree.item(item_id, "values"))
                # 更新远程版本列（第6列，索引5）
                if ext.name in remote_versions:
                    current_values[5] = remote_versions[ext.name]
                    self.tree.item(item_id, values=current_values)
    
    def _auto_fetch_remote_versions(self):
        """启动时自动获取远程版本（后台线程）"""
        def fetch():
            remote_versions = {}
            for ext in self.app_config.extensions:
                try:
                    client = GitHubClient(
                        github_token=self.app_config.settings.github_token,
                        timeout=self.app_config.settings.timeout
                    )
                    release = client.get_latest_release(ext.github_repo)
                    remote_ver = release.tag_name.lstrip("vV")
                    remote_versions[ext.name] = remote_ver
                except Exception:
                    remote_versions[ext.name] = "错误"
            
            # 在主线程中更新 UI
            self.after(0, lambda: self._update_remote_versions(remote_versions))
            self.after(0, lambda: self.status_var.set(f"已加载 {len(self.app_config.extensions)} 个插件的远程版本"))
        
        # 显示加载提示
        self.status_var.set("正在获取远程版本...")
        threading.Thread(target=fetch, daemon=True).start()
    
    def _save_config(self):
        s = self.app_config.settings
        data = {
            "extensions": [{"name": e.name, "extension_id": e.extension_id, "github_repo": e.github_repo,
                           "asset_pattern": e.asset_pattern, "browser": e.browser, 
                           "custom_path": e.custom_path} for e in self.app_config.extensions],
            "settings": {
                "download_dir": s.download_dir, "github_token": s.github_token,
                "check_interval_hours": s.check_interval_hours, "auto_install": s.auto_install,
                "proxy": s.proxy, "timeout": s.timeout,
                "chrome_profile": s.chrome_profile, "edge_profile": s.edge_profile,
                "webdav_url": s.webdav_url, "webdav_username": s.webdav_username,
                "webdav_password": s.webdav_password
            }
        }
        try:
            with open(self.config_path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            self.status_var.set(f"已保存: {self.config_path}")
            self.log_mgr.log(f"保存配置到 {self.config_path}")
        except Exception as e:
            messagebox.showerror("错误", f"保存失败: {e}")
    
    def _import_config(self):
        path = filedialog.askopenfilename(title="导入配置",
            filetypes=[("JSON", "*.json"), ("YAML", "*.yaml *.yml"), ("所有", "*.*")])
        if path:
            self.config_path = Path(path)
            self._load_config()
    
    def _export_config(self):
        path = filedialog.asksaveasfilename(title="导出配置", defaultextension=".json",
            filetypes=[("JSON", "*.json")],
            initialfile=f"browser_updater_config_{datetime.now().strftime('%Y%m%d')}.json")
        if path:
            self.config_path = Path(path)
            self._save_config()
    
    def _add_extension(self):
        dlg = ExtensionDialog(self)
        if dlg.result:
            self.app_config.extensions.append(dlg.result)
            self._refresh_list()
            self.status_var.set(f"已添加: {dlg.result.name}")
    
    def _edit_extension(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showwarning("提示", "请先选择一个插件")
            return
        idx = int(sel[0])
        dlg = ExtensionDialog(self, self.app_config.extensions[idx])
        if dlg.result:
            self.app_config.extensions[idx] = dlg.result
            self._refresh_list()
            self.status_var.set(f"已更新: {dlg.result.name}")
    
    def _delete_extension(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showwarning("提示", "请先选择一个插件")
            return
        idx = int(sel[0])
        ext = self.app_config.extensions[idx]
        if messagebox.askyesno("确认", f"删除 '{ext.name}'?"):
            del self.app_config.extensions[idx]
            self._refresh_list()
            self.status_var.set(f"已删除: {ext.name}")
    
    def _test_extension(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showwarning("提示", "请先选择一个插件")
            return
        idx = int(sel[0])
        ext = self.app_config.extensions[idx]
        VersionCheckDialog(self, ext, self.app_config.settings, self.log_mgr)
    
    def _check_all(self):
        """检查所有扩展的版本"""
        if not self.app_config.extensions:
            messagebox.showwarning("提示", "没有配置任何扩展")
            return
        CheckAllDialog(self, self.app_config.extensions, self.app_config.settings, self.log_mgr, 
                      on_complete=self._update_remote_versions)
    
    def _update_extension(self):
        """更新选中的扩展"""
        sel = self.tree.selection()
        if not sel:
            messagebox.showwarning("提示", "请先选择一个插件")
            return
        idx = int(sel[0])
        ext = self.app_config.extensions[idx]
        UpdateDialog(self, [ext], self.app_config.settings, self.log_mgr, on_complete=self._refresh_list)
    
    def _update_all(self):
        """更新所有扩展"""
        if not self.app_config.extensions:
            messagebox.showwarning("提示", "没有配置任何扩展")
            return
        if messagebox.askyesno("确认", f"确定要检查并更新所有 {len(self.app_config.extensions)} 个扩展吗？"):
            UpdateDialog(self, self.app_config.extensions, self.app_config.settings, self.log_mgr, on_complete=self._refresh_list)
    
    def _edit_settings(self):
        dlg = SettingsDialog(self, self.app_config.settings)
        if dlg.result:
            self.app_config.settings = dlg.result
            self._refresh_list()
            self.status_var.set("设置已更新")
    
    def _webdav_backup(self):
        s = self.app_config.settings
        if not s.webdav_url:
            messagebox.showwarning("提示", "请先在设置中配置 WebDAV")
            return
        
        # 询问加密密码
        password = simpledialog.askstring("加密备份", "请输入加密密码 (留空则不加密):", 
                                          show="*", parent=self)
        if password is None:  # 用户取消
            return
        
        try:
            client = WebDAVClient(s.webdav_url, s.webdav_username, s.webdav_password)
            data = {
                "extensions": [{"name": e.name, "extension_id": e.extension_id, "github_repo": e.github_repo,
                               "asset_pattern": e.asset_pattern, "browser": e.browser,
                               "custom_path": e.custom_path} for e in self.app_config.extensions],
                "settings": {
                    "download_dir": s.download_dir, "github_token": s.github_token,
                    "check_interval_hours": s.check_interval_hours, "auto_install": s.auto_install,
                    "proxy": s.proxy, "timeout": s.timeout,
                    "chrome_profile": s.chrome_profile, "edge_profile": s.edge_profile,
                    "webdav_url": s.webdav_url, "webdav_username": s.webdav_username,
                    "webdav_password": s.webdav_password
                }
            }
            
            json_data = json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8")
            
            if password:
                # 加密备份
                encrypted_data = BackupCrypto.encrypt(json_data, password)
                filename = f"backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.enc"
                client.backup_to_dir(filename, encrypted_data)
            else:
                # 不加密
                filename = f"backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
                client.backup_to_dir(filename, json_data)
            
            self.log_mgr.log(f"备份到 WebDAV: {filename}")
            messagebox.showinfo("成功", f"已备份到: {WebDAVClient.BACKUP_DIR}/{filename}")
        except Exception as e:
            messagebox.showerror("错误", f"备份失败: {e}")
    
    def _webdav_restore(self):
        s = self.app_config.settings
        if not s.webdav_url:
            messagebox.showwarning("提示", "请先在设置中配置 WebDAV")
            return
        try:
            client = WebDAVClient(s.webdav_url, s.webdav_username, s.webdav_password)
            backups = client.list_backups()
            if not backups:
                messagebox.showinfo("提示", "没有找到备份文件")
                return
            # 显示选择对话框
            RestoreDialog(self, client, backups, self._do_restore)
        except Exception as e:
            messagebox.showerror("错误", f"获取备份列表失败: {e}")
    
    def _do_restore(self, client, filename):
        """执行恢复操作"""
        try:
            raw_data = client.download_from_dir(filename)
            
            # 检查是否是加密文件
            if filename.endswith('.enc'):
                password = simpledialog.askstring("解密备份", "请输入解密密码:", 
                                                  show="*", parent=self)
                if password is None:
                    return
                try:
                    raw_data = BackupCrypto.decrypt(raw_data, password)
                except ValueError as e:
                    messagebox.showerror("错误", f"解密失败，密码可能不正确: {e}")
                    return
            
            data = json.loads(raw_data.decode("utf-8"))
            self.app_config.extensions = [
                ExtensionConfig(name=e["name"], extension_id=e["extension_id"], github_repo=e["github_repo"],
                               asset_pattern=e["asset_pattern"], browser=e.get("browser", "chrome"),
                               custom_path=e.get("custom_path", ""))
                for e in data.get("extensions", [])
            ]
            st = data.get("settings", {})
            self.app_config.settings = Settings(
                download_dir=st.get("download_dir", "./downloads"),
                github_token=st.get("github_token", ""),
                check_interval_hours=st.get("check_interval_hours", 24),
                auto_install=st.get("auto_install", False),
                proxy=st.get("proxy", ""),
                timeout=st.get("timeout", 20),
                chrome_profile=st.get("chrome_profile", ""),
                edge_profile=st.get("edge_profile", ""),
                webdav_url=st.get("webdav_url", ""),
                webdav_username=st.get("webdav_username", ""),
                webdav_password=st.get("webdav_password", "")
            )
            self._refresh_list()
            # 自动保存到本地
            self._save_config()
            self.log_mgr.log(f"从 WebDAV 恢复: {filename}")
            messagebox.showinfo("成功", "配置已恢复并保存到本地")
        except Exception as e:
            messagebox.showerror("错误", f"恢复失败: {e}")
    
    def _show_stats(self):
        StatsDialog(self, self.log_mgr.get_stats())
    
    def _show_logs(self):
        LogDialog(self, self.log_mgr.get_logs())
    
    def _show_background_task(self):
        BackgroundTaskDialog(self, str(self.config_path), self.app_config.settings.check_interval_hours)


def run_config_ui(config_path="config.json"):
    app = ConfigUI(config_path)
    app.mainloop()


if __name__ == "__main__":
    run_config_ui()
