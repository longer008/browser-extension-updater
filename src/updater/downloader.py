# -*- coding: utf-8 -*-
"""
文件下载器
File downloader for downloading extension files from GitHub.
"""

import time
from pathlib import Path
from typing import Callable, Optional

import requests


ProgressCallback = Callable[[int, Optional[int], Optional[float]], None]


class DownloadError(Exception):
    """下载错误基类"""
    def __init__(self, message: str, url: Optional[str] = None):
        self.url = url
        self.message = message
        super().__init__(f"{message}: {url}" if url else message)


class IntegrityError(Exception):
    """文件完整性验证错误"""
    def __init__(self, message: str, file_path: Optional[Path] = None):
        self.file_path = file_path
        self.message = message
        super().__init__(f"{message}: {file_path}" if file_path else message)


class Downloader:
    """文件下载器"""
    
    DEFAULT_TIMEOUT = 60
    DEFAULT_MAX_RETRIES = 3
    DEFAULT_RETRY_DELAY = 2
    DEFAULT_CHUNK_SIZE = 8192
    
    def __init__(
        self,
        timeout: int = DEFAULT_TIMEOUT,
        max_retries: int = DEFAULT_MAX_RETRIES,
        retry_delay: int = DEFAULT_RETRY_DELAY,
        chunk_size: int = DEFAULT_CHUNK_SIZE,
        github_token: Optional[str] = None
    ):
        self.timeout = timeout
        self.max_retries = max_retries
        self.retry_delay = retry_delay
        self.chunk_size = chunk_size
        self.github_token = github_token
        self._session = requests.Session()
        self._setup_headers()

    def _setup_headers(self) -> None:
        headers = {
            "User-Agent": "Browser-Extension-Updater/1.0",
            "Accept": "application/octet-stream",
        }
        if self.github_token:
            headers["Authorization"] = f"token {self.github_token}"
        self._session.headers.update(headers)
    
    def _ensure_directory(self, dest_path: Path) -> None:
        parent_dir = dest_path.parent
        try:
            parent_dir.mkdir(parents=True, exist_ok=True)
        except OSError as e:
            raise DownloadError(f"无法创建目录 '{parent_dir}': {e}")

    def _download_with_retry(
        self, url: str, dest_path: Path, progress_callback: Optional[ProgressCallback] = None
    ) -> Path:
        last_error: Optional[Exception] = None
        for attempt in range(self.max_retries):
            try:
                return self._do_download(url, dest_path, progress_callback)
            except requests.exceptions.Timeout:
                last_error = DownloadError(f"下载超时（尝试 {attempt + 1}/{self.max_retries}）", url)
                if attempt < self.max_retries - 1:
                    time.sleep(self.retry_delay)
            except requests.exceptions.ConnectionError as e:
                last_error = DownloadError(f"网络连接错误: {e}", url)
                if attempt < self.max_retries - 1:
                    time.sleep(self.retry_delay)
            except requests.exceptions.RequestException as e:
                raise DownloadError(f"请求错误: {e}", url)
            except DownloadError:
                raise
            except OSError as e:
                raise DownloadError(f"文件写入错误: {e}", url)
        if last_error:
            raise last_error
        raise DownloadError("下载失败", url)
    
    def _do_download(
        self, url: str, dest_path: Path, progress_callback: Optional[ProgressCallback] = None
    ) -> Path:
        response = self._session.get(url, timeout=self.timeout, stream=True, allow_redirects=True)
        
        if response.status_code == 404:
            raise DownloadError("文件未找到 (404)", url)
        elif response.status_code == 403:
            raise DownloadError("访问被拒绝 (403)", url)
        elif response.status_code != 200:
            raise DownloadError(f"HTTP 错误 {response.status_code}: {response.reason}", url)
        
        content_length = response.headers.get("Content-Length")
        total_bytes: Optional[int] = int(content_length) if content_length else None
        
        downloaded_bytes = 0
        with open(dest_path, "wb") as f:
            for chunk in response.iter_content(chunk_size=self.chunk_size):
                if chunk:
                    f.write(chunk)
                    downloaded_bytes += len(chunk)
                    if progress_callback:
                        percentage = (downloaded_bytes / total_bytes * 100) if total_bytes else None
                        progress_callback(downloaded_bytes, total_bytes, percentage)
        return dest_path

    def verify_size(self, file_path: Path, expected_size: int) -> bool:
        """验证文件大小"""
        if not file_path.exists() or not file_path.is_file():
            return False
        try:
            return file_path.stat().st_size == expected_size
        except OSError:
            return False
    
    def verify_download(self, file_path: Path, expected_size: Optional[int] = None) -> bool:
        """验证下载文件的完整性"""
        if not file_path.exists() or not file_path.is_file():
            return False
        if expected_size is not None:
            return self.verify_size(file_path, expected_size)
        return True
    
    def download(
        self,
        url: str,
        dest_path: Path,
        progress_callback: Optional[ProgressCallback] = None,
        expected_size: Optional[int] = None
    ) -> Path:
        """从指定 URL 下载文件到目标路径"""
        self._ensure_directory(dest_path)
        result_path = self._download_with_retry(url, dest_path, progress_callback)
        
        if expected_size is not None and not self.verify_download(result_path, expected_size):
            try:
                result_path.unlink()
            except OSError:
                pass
            raise IntegrityError(f"文件大小不匹配：预期 {expected_size} 字节", result_path)
        
        return result_path
