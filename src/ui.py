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
import base64
from urllib import request

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).parent.parent))
    from src.config import ExtensionConfig, Settings, Config, load_config
    from src.github import GitHubClient
    from src.browser import ChromeExtensionReader, EdgeExtensionReader
else:
    from .config import ExtensionConfig, Settings, Config, load_config
    from .github import GitHubClient
    from .browser import ChromeExtensionReader, EdgeExtensionReader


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
    
    def get_stats(self): return self._stats.copy()
    def get_logs(self, n=100):
        if not self.log_file.exists(): return "暂无日志"
        return "".join(open(self.log_file, "r", encoding="utf-8").readlines()[-n:])


class WebDAVClient:
    def __init__(self, url, username, password, timeout=30):
        self.url = url.rstrip("/")
        self.auth = base64.b64encode(f"{username}:{password}".encode()).decode()
        self.timeout = timeout
    
    def _req(self, method, path, data=None):
        req = request.Request(f"{self.url}/{path}", data=data, method=method)
        req.add_header("Authorization", f"Basic {self.auth}")
        if data: req.add_header("Content-Type", "application/json")
        with request.urlopen(req, timeout=self.timeout) as r: return r.read()
    
    def upload(self, path, data): self._req("PUT", path, data)
    def download(self, path): return self._req("GET", path)


class WebDAVDialog(tk.Toplevel):
    def __init__(self, parent, settings=None):
        super().__init__(parent)
        self.result = None
        self.title("WebDAV 设置")
        self.geometry("400x200")
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()
        settings = settings or {}
        frame = ttk.Frame(self, padding=20)
        frame.pack(fill=tk.BOTH, expand=True)
        
        ttk.Label(frame, text="服务器地址:").grid(row=0, column=0, sticky=tk.W, pady=5)
        self.url_var = tk.StringVar(value=settings.get("url", ""))
        ttk.Entry(frame, textvariable=self.url_var, width=35).grid(row=0, column=1, pady=5)
        
        ttk.Label(frame, text="用户名:").grid(row=1, column=0, sticky=tk.W, pady=5)
        self.user_var = tk.StringVar(value=settings.get("username", ""))
        ttk.Entry(frame, textvariable=self.user_var, width=35).grid(row=1, column=1, pady=5)
        
        ttk.Label(frame, text="密码:").grid(row=2, column=0, sticky=tk.W, pady=5)
        self.pass_var = tk.StringVar(value=settings.get("password", ""))
        ttk.Entry(frame, textvariable=self.pass_var, width=35, show="*").grid(row=2, column=1, pady=5)
        
        btn = ttk.Frame(frame)
        btn.grid(row=3, column=0, columnspan=2, pady=15)
        ttk.Button(btn, text="确定", command=self._ok, width=10).pack(side=tk.LEFT, padx=10)
        ttk.Button(btn, text="取消", command=self.destroy, width=10).pack(side=tk.LEFT)
        center_window(self, parent)
        self.wait_window()
    
    def _ok(self):
        self.result = {"url": self.url_var.get(), "username": self.user_var.get(), "password": self.pass_var.get()}
        self.destroy()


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
        self.geometry("480x400")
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
        
        btn = ttk.Frame(self)
        btn.pack(pady=10)
        ttk.Button(btn, text="确定", command=self._ok, width=10).pack(side=tk.LEFT, padx=10)
        ttk.Button(btn, text="取消", command=self.destroy, width=10).pack(side=tk.LEFT)
        center_window(self, parent)
        self.wait_window()
    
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
            edge_profile=self.edge_var.get()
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


class VersionCheckDialog(tk.Toplevel):
    def __init__(self, parent, ext: ExtensionConfig, settings: Settings):
        super().__init__(parent)
        self.title(f"检查版本 - {ext.name}")
        self.geometry("500x260")
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()
        
        self.ext = ext
        self.settings = settings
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
            self.after(0, lambda: self._show_result(local, remote, ext_path))
        except Exception as e:
            if not self._cancelled:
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
    def __init__(self, parent, extensions: list, settings: Settings, log_mgr: LogManager):
        super().__init__(parent)
        self.title("更新扩展")
        self.geometry("550x400")
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()
        
        self.extensions = extensions
        self.settings = settings
        self.log_mgr = log_mgr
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
        
        try:
            updater = ExtensionUpdater(self.settings)
        except Exception as e:
            self._log(f"初始化失败: {e}")
            self.after(0, lambda: self._finish(0, 0, total))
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
                else:
                    self._log(f"  ✓ 下载完成，请手动安装")
                
                updated += 1
                self.log_mgr.record_check(ext.name, local_ver or "", remote_ver)
                
            except Exception as e:
                self._log(f"  ✗ 错误: {e}")
                failed += 1
        
        self.after(0, lambda: self._finish(updated, failed, skipped))
    
    def _finish(self, updated, failed, skipped):
        self.progress.configure(value=100)
        self.status_var.set(f"完成! 更新: {updated}, 失败: {failed}, 跳过: {skipped}")
        self.btn.config(text="关闭", command=self.destroy)
        self._log(f"\n===== 完成 =====")
        self._log(f"更新: {updated}, 失败: {failed}, 跳过: {skipped}")


class ConfigUI(tk.Tk):
    def __init__(self, config_path="config.json"):
        super().__init__()
        self.config_path = Path(config_path)
        self.app_config = Config()
        self.log_mgr = LogManager()
        self.webdav_settings = {}
        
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
    
    def _create_menu(self):
        menubar = tk.Menu(self)
        
        file_menu = tk.Menu(menubar, tearoff=0)
        file_menu.add_command(label="导入配置...", command=self._import_config)
        file_menu.add_command(label="导出配置...", command=self._export_config)
        file_menu.add_separator()
        file_menu.add_command(label="退出", command=self.quit)
        menubar.add_cascade(label="文件", menu=file_menu)
        
        webdav_menu = tk.Menu(menubar, tearoff=0)
        webdav_menu.add_command(label="WebDAV 设置...", command=self._webdav_settings)
        webdav_menu.add_command(label="备份到云端", command=self._webdav_backup)
        webdav_menu.add_command(label="从云端恢复", command=self._webdav_restore)
        menubar.add_cascade(label="云同步", menu=webdav_menu)
        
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
        ttk.Button(toolbar, text="检查", command=self._test_extension, width=8).pack(side=tk.LEFT, padx=2)
        ttk.Button(toolbar, text="更新", command=self._update_extension, width=8).pack(side=tk.LEFT, padx=2)
        ttk.Button(toolbar, text="全部更新", command=self._update_all, width=10).pack(side=tk.LEFT, padx=2)
        ttk.Separator(toolbar, orient=tk.VERTICAL).pack(side=tk.LEFT, fill=tk.Y, padx=5)
        ttk.Button(toolbar, text="保存", command=self._save_config, width=8).pack(side=tk.LEFT, padx=2)
        ttk.Button(toolbar, text="刷新", command=self._refresh_list, width=8).pack(side=tk.LEFT, padx=2)
    
    def _create_widgets(self):
        main = ttk.Frame(self, padding=5)
        main.pack(fill=tk.BOTH, expand=True)
        
        cols = ("name", "browser", "repo", "pattern", "local_ver")
        self.tree = ttk.Treeview(main, columns=cols, show="headings", selectmode="browse")
        self.tree.heading("name", text="插件名称")
        self.tree.heading("browser", text="浏览器")
        self.tree.heading("repo", text="GitHub 仓库")
        self.tree.heading("pattern", text="资源模式")
        self.tree.heading("local_ver", text="本地版本")
        
        self.tree.column("name", width=140)
        self.tree.column("browser", width=70)
        self.tree.column("repo", width=180)
        self.tree.column("pattern", width=100)
        self.tree.column("local_ver", width=100)
        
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
            
            self.tree.insert("", tk.END, iid=str(i), values=(
                ext.name, ext.browser, ext.github_repo, ext.asset_pattern, local_ver
            ))
        self.status_var.set(f"已刷新 {len(self.app_config.extensions)} 个插件")
    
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
                "chrome_profile": s.chrome_profile, "edge_profile": s.edge_profile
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
        VersionCheckDialog(self, ext, self.app_config.settings)
    
    def _update_extension(self):
        """更新选中的扩展"""
        sel = self.tree.selection()
        if not sel:
            messagebox.showwarning("提示", "请先选择一个插件")
            return
        idx = int(sel[0])
        ext = self.app_config.extensions[idx]
        UpdateDialog(self, [ext], self.app_config.settings, self.log_mgr)
        self._refresh_list()
    
    def _update_all(self):
        """更新所有扩展"""
        if not self.app_config.extensions:
            messagebox.showwarning("提示", "没有配置任何扩展")
            return
        if messagebox.askyesno("确认", f"确定要检查并更新所有 {len(self.app_config.extensions)} 个扩展吗？"):
            UpdateDialog(self, self.app_config.extensions, self.app_config.settings, self.log_mgr)
            self._refresh_list()
    
    def _edit_settings(self):
        dlg = SettingsDialog(self, self.app_config.settings)
        if dlg.result:
            self.app_config.settings = dlg.result
            self._refresh_list()
            self.status_var.set("设置已更新")

    def _webdav_settings(self):
        dlg = WebDAVDialog(self, self.webdav_settings)
        if dlg.result:
            self.webdav_settings = dlg.result
            self.status_var.set("WebDAV 设置已更新")
    
    def _webdav_backup(self):
        if not self.webdav_settings.get("url"):
            messagebox.showwarning("提示", "请先配置 WebDAV 设置")
            return
        try:
            client = WebDAVClient(self.webdav_settings["url"], 
                                  self.webdav_settings["username"],
                                  self.webdav_settings["password"])
            s = self.app_config.settings
            data = {
                "extensions": [{"name": e.name, "extension_id": e.extension_id, "github_repo": e.github_repo,
                               "asset_pattern": e.asset_pattern, "browser": e.browser} for e in self.app_config.extensions],
                "settings": {
                    "download_dir": s.download_dir, "github_token": s.github_token,
                    "check_interval_hours": s.check_interval_hours, "auto_install": s.auto_install,
                    "proxy": s.proxy, "timeout": s.timeout,
                    "chrome_profile": s.chrome_profile, "edge_profile": s.edge_profile
                }
            }
            filename = f"browser_updater_backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
            client.upload(filename, json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8"))
            self.log_mgr.log(f"备份到 WebDAV: {filename}")
            messagebox.showinfo("成功", f"已备份到: {filename}")
        except Exception as e:
            messagebox.showerror("错误", f"备份失败: {e}")
    
    def _webdav_restore(self):
        if not self.webdav_settings.get("url"):
            messagebox.showwarning("提示", "请先配置 WebDAV 设置")
            return
        filename = simpledialog.askstring("恢复", "输入备份文件名:", parent=self)
        if not filename: return
        try:
            client = WebDAVClient(self.webdav_settings["url"],
                                  self.webdav_settings["username"],
                                  self.webdav_settings["password"])
            data = json.loads(client.download(filename).decode("utf-8"))
            self.app_config.extensions = [
                ExtensionConfig(name=e["name"], extension_id=e["extension_id"], github_repo=e["github_repo"],
                               asset_pattern=e["asset_pattern"], browser=e.get("browser", "chrome"))
                for e in data.get("extensions", [])
            ]
            s = data.get("settings", {})
            self.app_config.settings = Settings(
                download_dir=s.get("download_dir", "./downloads"),
                github_token=s.get("github_token", ""),
                check_interval_hours=s.get("check_interval_hours", 24),
                auto_install=s.get("auto_install", False),
                proxy=s.get("proxy", ""),
                timeout=s.get("timeout", 20),
                chrome_profile=s.get("chrome_profile", ""),
                edge_profile=s.get("edge_profile", "")
            )
            self._refresh_list()
            self.log_mgr.log(f"从 WebDAV 恢复: {filename}")
            messagebox.showinfo("成功", "配置已恢复")
        except Exception as e:
            messagebox.showerror("错误", f"恢复失败: {e}")
    
    def _show_stats(self):
        StatsDialog(self, self.log_mgr.get_stats())
    
    def _show_logs(self):
        LogDialog(self, self.log_mgr.get_logs())


def run_config_ui(config_path="config.json"):
    app = ConfigUI(config_path)
    app.mainloop()


if __name__ == "__main__":
    run_config_ui()
