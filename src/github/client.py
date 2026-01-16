# -*- coding: utf-8 -*-
"""
GitHub API 客户端
GitHub API client for fetching release information.
"""

import fnmatch
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional

import requests


@dataclass
class Asset:
    """GitHub Release 资源文件信息"""
    name: str
    browser_download_url: str
    size: int
    content_type: str = ""
    download_count: int = 0
    id: int = 0


@dataclass
class Release:
    """GitHub Release 信息"""
    tag_name: str
    name: str
    assets: List[Asset] = field(default_factory=list)
    body: str = ""
    draft: bool = False
    prerelease: bool = False
    published_at: str = ""
    html_url: str = ""
    id: int = 0


class GitHubClientError(Exception):
    """GitHub 客户端错误基类"""
    pass


class GitHubAPIError(GitHubClientError):
    """GitHub API 请求错误"""
    def __init__(self, message: str, status_code: Optional[int] = None):
        super().__init__(message)
        self.status_code = status_code


class GitHubRateLimitError(GitHubClientError):
    """GitHub API 速率限制错误"""
    pass


class GitHubNotFoundError(GitHubClientError):
    """GitHub 资源未找到错误"""
    pass


class GitHubNetworkError(GitHubClientError):
    """GitHub 网络错误（可重试）"""
    pass


class GitHubClient:
    """GitHub API 客户端，用于获取 Release 信息和下载资源文件"""
    
    BASE_URL = "https://api.github.com"
    DEFAULT_TIMEOUT = 30
    DEFAULT_MAX_RETRIES = 3
    DEFAULT_RETRY_DELAY = 2
    
    def __init__(
        self, 
        github_token: Optional[str] = None, 
        timeout: int = DEFAULT_TIMEOUT,
        max_retries: int = DEFAULT_MAX_RETRIES,
        retry_delay: int = DEFAULT_RETRY_DELAY
    ):
        """
        初始化 GitHub 客户端
        
        Args:
            github_token: GitHub 个人访问令牌（可选），用于提高 API 速率限制
            timeout: HTTP 请求超时时间（秒）
            max_retries: 网络错误时的最大重试次数（默认 3 次）
            retry_delay: 重试间隔时间（秒，默认 2 秒）
        """
        self.github_token = github_token
        self.timeout = timeout
        self.max_retries = max_retries
        self.retry_delay = retry_delay
        self._session = requests.Session()
        self._setup_headers()
    
    def _setup_headers(self) -> None:
        """设置 HTTP 请求头"""
        headers = {
            "User-Agent": "Browser-Extension-Updater/1.0",
            "Accept": "application/vnd.github.v3+json",
        }
        if self.github_token:
            headers["Authorization"] = f"token {self.github_token}"
        self._session.headers.update(headers)
    
    def _make_request(self, url: str) -> dict:
        """
        发送 HTTP GET 请求，带有自动重试机制
        
        对于网络错误（超时、连接错误）会自动重试，最多重试 max_retries 次，
        每次重试间隔 retry_delay 秒。对于 4xx 错误不会重试。
        
        Args:
            url: 请求 URL
            
        Returns:
            JSON 响应数据
            
        Raises:
            GitHubRateLimitError: API 速率限制
            GitHubNotFoundError: 资源未找到
            GitHubNetworkError: 网络错误（重试后仍失败）
            GitHubAPIError: 其他 API 错误
        """
        last_error: Optional[Exception] = None
        
        for attempt in range(self.max_retries):
            try:
                response = self._session.get(url, timeout=self.timeout)
                
                if response.status_code == 200:
                    return response.json()
                elif response.status_code == 403:
                    # 检查是否是速率限制
                    if "rate limit" in response.text.lower():
                        raise GitHubRateLimitError(
                            "GitHub API 速率限制已达到，请配置 GitHub Token 或稍后重试"
                        )
                    raise GitHubAPIError(f"访问被拒绝: {response.text}", response.status_code)
                elif response.status_code == 404:
                    raise GitHubNotFoundError(f"资源未找到: {url}")
                else:
                    # 对于其他非 2xx 状态码，不重试
                    raise GitHubAPIError(
                        f"GitHub API 请求失败: {response.status_code} - {response.text}",
                        response.status_code
                    )
            except requests.exceptions.Timeout as e:
                last_error = GitHubNetworkError(f"请求超时: {url}")
                # 网络错误，进行重试
                if attempt < self.max_retries - 1:
                    time.sleep(self.retry_delay)
                    continue
            except requests.exceptions.ConnectionError as e:
                last_error = GitHubNetworkError(f"网络连接错误: {url}")
                # 网络错误，进行重试
                if attempt < self.max_retries - 1:
                    time.sleep(self.retry_delay)
                    continue
            except requests.exceptions.RequestException as e:
                # 其他请求异常，不重试
                raise GitHubAPIError(f"请求错误: {str(e)}")
        
        # 所有重试都失败了
        if last_error:
            raise last_error
        raise GitHubAPIError(f"请求失败: {url}")

    
    def _parse_asset(self, asset_data: dict) -> Asset:
        """
        解析资源文件数据
        
        Args:
            asset_data: GitHub API 返回的资源文件数据
            
        Returns:
            Asset 对象
        """
        return Asset(
            name=asset_data.get("name", ""),
            browser_download_url=asset_data.get("browser_download_url", ""),
            size=asset_data.get("size", 0),
            content_type=asset_data.get("content_type", ""),
            download_count=asset_data.get("download_count", 0),
            id=asset_data.get("id", 0),
        )
    
    def _parse_release(self, release_data: dict) -> Release:
        """
        解析 Release 数据
        
        Args:
            release_data: GitHub API 返回的 Release 数据
            
        Returns:
            Release 对象
        """
        assets = [
            self._parse_asset(asset) 
            for asset in release_data.get("assets", [])
        ]
        
        return Release(
            tag_name=release_data.get("tag_name", ""),
            name=release_data.get("name", ""),
            assets=assets,
            body=release_data.get("body", ""),
            draft=release_data.get("draft", False),
            prerelease=release_data.get("prerelease", False),
            published_at=release_data.get("published_at", ""),
            html_url=release_data.get("html_url", ""),
            id=release_data.get("id", 0),
        )
    
    def _normalize_repo(self, repo: str) -> str:
        """
        规范化 GitHub 仓库地址
        
        支持以下格式：
        - owner/repo
        - https://github.com/owner/repo
        - github.com/owner/repo
        """
        repo = repo.strip()
        # 移除 https://github.com/ 或 http://github.com/ 前缀
        if repo.startswith("https://github.com/"):
            repo = repo[19:]
        elif repo.startswith("http://github.com/"):
            repo = repo[18:]
        elif repo.startswith("github.com/"):
            repo = repo[11:]
        # 移除末尾的斜杠和 .git
        repo = repo.rstrip("/")
        if repo.endswith(".git"):
            repo = repo[:-4]
        return repo
    
    def get_latest_release(self, repo: str) -> Release:
        """
        获取指定仓库的最新 Release 信息
        
        Args:
            repo: GitHub 仓库，格式为 "owner/repo" 或完整 URL
            
        Returns:
            Release 对象，包含最新版本信息
            
        Raises:
            GitHubNotFoundError: 仓库或 Release 未找到
            GitHubRateLimitError: API 速率限制
            GitHubAPIError: 其他 API 错误
        """
        repo = self._normalize_repo(repo)
        url = f"{self.BASE_URL}/repos/{repo}/releases/latest"
        release_data = self._make_request(url)
        return self._parse_release(release_data)
    
    def find_matching_asset(self, release: Release, pattern: str) -> Optional[Asset]:
        """
        在 Release 中查找匹配指定模式的资源文件
        
        使用 fnmatch 进行模式匹配，支持通配符：
        - * 匹配任意数量的字符
        - ? 匹配单个字符
        - [seq] 匹配 seq 中的任意字符
        - [!seq] 匹配不在 seq 中的任意字符
        
        Args:
            release: Release 对象，包含资源文件列表
            pattern: 文件名匹配模式（如 "*.crx", "uBlock0_*.chromium.zip"）
            
        Returns:
            匹配的第一个 Asset 对象，如果没有匹配则返回 None
            
        Examples:
            >>> client = GitHubClient()
            >>> release = client.get_latest_release("user/repo")
            >>> asset = client.find_matching_asset(release, "*.crx")
            >>> if asset:
            ...     print(f"Found: {asset.name}")
        """
        for asset in release.assets:
            if fnmatch.fnmatch(asset.name, pattern):
                return asset
        return None
    
    def download_asset(self, asset_url: str, dest_path: Path) -> None:
        """
        下载 Release 资源文件
        
        注意：此方法将在 downloader 模块中实现完整功能，
        这里只是一个占位符接口。
        
        Args:
            asset_url: 资源文件下载 URL
            dest_path: 目标保存路径
            
        Raises:
            NotImplementedError: 此方法需要在 downloader 模块中实现
        """
        # 占位符实现，完整功能将在 task 6.1 (downloader 模块) 中实现
        raise NotImplementedError(
            "download_asset 方法将在 downloader 模块中实现，"
            "请使用 updater.downloader 模块进行文件下载"
        )
