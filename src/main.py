# -*- coding: utf-8 -*-
"""
程序入口模块
Main entry point for the browser extension updater.
"""

import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

# 支持直接运行和作为模块运行
if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).parent.parent))
    from src.config import ExtensionConfig, Settings, Config
    from src.browser import ChromeExtensionReader, EdgeExtensionReader, BrowserExtensionReader
    from src.github import GitHubClient, Release, Asset
    from src.updater import VersionComparator, Downloader, Installer
else:
    from .config import ExtensionConfig, Settings, Config
    from .browser import ChromeExtensionReader, EdgeExtensionReader, BrowserExtensionReader
    from .github import GitHubClient, Release, Asset
    from .updater import VersionComparator, Downloader, Installer


@dataclass
class UpdateInfo:
    """更新信息"""
    extension_name: str
    extension_id: str
    local_version: Optional[str]
    remote_version: str
    needs_update: bool
    release: Release
    asset: Optional[Asset]
    download_url: Optional[str] = None


class ExtensionUpdater:
    """插件更新器主类"""
    
    def __init__(self, settings: Settings):
        self.settings = settings
        self.github_client = GitHubClient(github_token=settings.github_token)
        self.downloader = Downloader(github_token=settings.github_token)
        self.installer = Installer()
        self._browser_readers: dict[str, BrowserExtensionReader] = {}
    
    def _get_browser_reader(self, browser: str) -> BrowserExtensionReader:
        """获取浏览器插件读取器"""
        if browser not in self._browser_readers:
            if browser.lower() == "chrome":
                self._browser_readers[browser] = ChromeExtensionReader()
            elif browser.lower() == "edge":
                self._browser_readers[browser] = EdgeExtensionReader()
            else:
                raise ValueError(f"不支持的浏览器: {browser}")
        return self._browser_readers[browser]

    def _parse_version_from_tag(self, tag_name: str) -> str:
        """从 tag 名称解析版本号"""
        version = tag_name.strip()
        if version.lower().startswith('v'):
            version = version[1:]
        return version
    
    def check_update(self, config: ExtensionConfig) -> UpdateInfo:
        """检查单个插件更新
        
        Args:
            config: 插件配置
            
        Returns:
            UpdateInfo 对象，包含更新信息
        """
        # 获取本地版本
        reader = self._get_browser_reader(config.browser)
        local_version = reader.get_extension_version(config.extension_id)
        
        # 获取远程版本
        release = self.github_client.get_latest_release(config.github_repo)
        remote_version = self._parse_version_from_tag(release.tag_name)
        
        # 查找匹配的资源文件
        asset = self.github_client.find_matching_asset(release, config.asset_pattern)
        
        # 比较版本
        needs_update = False
        if local_version is None:
            needs_update = True  # 本地未安装，需要安装
        else:
            try:
                needs_update = VersionComparator.needs_update(local_version, remote_version)
            except ValueError:
                needs_update = True  # 版本号无效，建议更新
        
        return UpdateInfo(
            extension_name=config.name,
            extension_id=config.extension_id,
            local_version=local_version,
            remote_version=remote_version,
            needs_update=needs_update,
            release=release,
            asset=asset,
            download_url=asset.browser_download_url if asset else None
        )
    
    def download_update(self, update_info: UpdateInfo, dest_dir: Optional[Path] = None) -> Path:
        """下载更新文件
        
        Args:
            update_info: 更新信息
            dest_dir: 下载目录，默认使用配置中的 download_dir
            
        Returns:
            下载文件的路径
        """
        if update_info.asset is None:
            raise ValueError(f"没有找到匹配的资源文件: {update_info.extension_name}")
        
        if dest_dir is None:
            dest_dir = Path(self.settings.download_dir)
        
        dest_path = dest_dir / update_info.asset.name
        
        return self.downloader.download(
            url=update_info.download_url,
            dest_path=dest_path,
            expected_size=update_info.asset.size
        )

    def install_update(
        self, file_path: Path, config: ExtensionConfig, version: str
    ) -> Path:
        """安装更新
        
        Args:
            file_path: 下载的文件路径
            config: 插件配置
            version: 版本号
            
        Returns:
            安装后的插件目录路径
        """
        reader = self._get_browser_reader(config.browser)
        extension_dir = reader.extensions_dir / config.extension_id
        
        return self.installer.install_extension(
            zip_path=file_path,
            extension_dir=extension_dir,
            version=version
        )
    
    def update_extension(self, config: ExtensionConfig, force: bool = False) -> Optional[Path]:
        """检查并更新单个插件
        
        Args:
            config: 插件配置
            force: 是否强制更新
            
        Returns:
            如果更新成功返回安装路径，否则返回 None
        """
        update_info = self.check_update(config)
        
        if not update_info.needs_update and not force:
            return None
        
        if update_info.asset is None:
            return None
        
        # 下载
        file_path = self.download_update(update_info)
        
        # 安装
        installed_path = self.install_update(
            file_path, config, update_info.remote_version
        )
        
        return installed_path


def main():
    """Main entry point."""
    pass


if __name__ == "__main__":
    main()
