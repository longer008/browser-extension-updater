# -*- coding: utf-8 -*-
"""
Chrome 插件检测模块
Chrome extension detection module.
"""

import json
import os
from pathlib import Path
from typing import Optional, List

from packaging.version import Version, InvalidVersion

from .base import BrowserExtensionReader


class ChromeExtensionReader(BrowserExtensionReader):
    """
    Chrome 浏览器插件读取器。
    
    支持多个 Profile 目录自动搜索。
    """
    
    def __init__(self, extensions_dir: Optional[Path] = None, profile: Optional[str] = None):
        """
        初始化 Chrome 插件读取器。
        
        Args:
            extensions_dir: 自定义插件目录路径
            profile: Profile 名称 (如 "Default", "Profile 1" 等)，为 None 时自动搜索
        """
        self._custom_dir = extensions_dir
        self._profile = profile
        self._extensions_dir = extensions_dir or self._find_extensions_dir()
    
    def _get_user_data_dir(self) -> Path:
        """获取 Chrome User Data 目录"""
        local_app_data = os.environ.get('LOCALAPPDATA')
        if not local_app_data:
            raise OSError("LOCALAPPDATA environment variable is not set")
        return Path(local_app_data) / "Google" / "Chrome" / "User Data"
    
    def _find_extensions_dir(self) -> Path:
        """
        查找插件目录，支持多个 Profile。
        
        搜索顺序：
        1. 指定的 profile
        2. Default
        3. Profile 1, Profile 2, ...
        """
        user_data = self._get_user_data_dir()
        
        if self._profile:
            return user_data / self._profile / "Extensions"
        
        # 尝试 Default
        default_ext = user_data / "Default" / "Extensions"
        if default_ext.exists():
            return default_ext
        
        # 搜索其他 Profile
        if user_data.exists():
            for item in sorted(user_data.iterdir()):
                if item.is_dir() and item.name.startswith("Profile"):
                    ext_dir = item / "Extensions"
                    if ext_dir.exists():
                        return ext_dir
        
        # 返回默认路径（即使不存在）
        return default_ext
    
    def _get_default_extensions_dir(self) -> Path:
        """获取默认插件目录（兼容旧代码）"""
        return self._find_extensions_dir()
    
    def get_all_profiles(self) -> List[str]:
        """获取所有可用的 Profile 列表"""
        profiles = []
        try:
            user_data = self._get_user_data_dir()
            if user_data.exists():
                for item in user_data.iterdir():
                    if item.is_dir():
                        ext_dir = item / "Extensions"
                        if ext_dir.exists():
                            profiles.append(item.name)
        except:
            pass
        return profiles
    
    @property
    def extensions_dir(self) -> Path:
        """
        获取 Chrome 插件目录路径。
        
        Get the Chrome extensions directory path.
        
        Returns:
            Path to the Chrome extensions directory.
        """
        return self._extensions_dir
    
    def get_extension_path(self, extension_id: str) -> Optional[Path]:
        """
        获取指定插件的安装路径。
        
        Get the installation path of a specific extension.
        
        Args:
            extension_id: The unique identifier of the Chrome extension.
        
        Returns:
            The Path to the extension's directory, or None if the extension
            is not found or the extensions directory doesn't exist.
        """
        if not self._extensions_dir.exists():
            return None
        
        extension_path = self._extensions_dir / extension_id
        if extension_path.exists() and extension_path.is_dir():
            return extension_path
        
        return None
    
    def _read_manifest(self, manifest_path: Path) -> Optional[dict]:
        """
        读取并解析 manifest.json 文件。
        
        Read and parse a manifest.json file.
        
        This method handles common error cases gracefully:
        - File not found: Returns None
        - JSON parsing errors: Returns None
        - Other I/O errors: Returns None
        
        Args:
            manifest_path: Path to the manifest.json file.
        
        Returns:
            A dictionary containing the parsed manifest data, or None if
            the file cannot be read or parsed. The manifest typically contains
            fields like:
            - name: Extension name
            - version: Extension version string
            - manifest_version: Manifest format version (2 or 3)
            - description: Extension description
            - permissions: List of required permissions
        """
        try:
            with open(manifest_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except FileNotFoundError:
            # File does not exist
            return None
        except json.JSONDecodeError:
            # Invalid JSON format
            return None
        except (IOError, OSError):
            # Other I/O errors (permission denied, etc.)
            return None
    
    def get_extension_version(self, extension_id: str) -> Optional[str]:
        """
        获取已安装插件的版本号。
        
        Get the version number of an installed extension.
        
        This method:
        1. Finds all version directories under the extension path
        2. Reads manifest.json from each version directory
        3. Extracts the "version" field from each manifest
        4. Returns the highest version number using packaging.version for comparison
        
        Args:
            extension_id: The unique identifier of the Chrome extension.
        
        Returns:
            The version string of the installed extension (highest version found),
            or None if the extension is not found, has no valid version directories,
            or cannot be read.
        """
        # Get the extension path
        extension_path = self.get_extension_path(extension_id)
        if extension_path is None:
            return None
        
        # Find all version directories and extract versions from manifest.json
        versions: List[tuple[Version, str]] = []
        
        try:
            for item in extension_path.iterdir():
                if not item.is_dir():
                    continue
                
                # Read manifest.json from this version directory
                manifest_path = item / "manifest.json"
                manifest = self._read_manifest(manifest_path)
                
                if manifest is None:
                    continue
                
                # Extract version from manifest
                version_str = manifest.get("version")
                if not version_str or not isinstance(version_str, str):
                    continue
                
                # Parse version using packaging.version
                try:
                    parsed_version = Version(version_str)
                    versions.append((parsed_version, version_str))
                except InvalidVersion:
                    # Skip invalid version strings
                    continue
        except (OSError, IOError):
            # Handle directory access errors
            return None
        
        # Return the highest version
        if not versions:
            return None
        
        # Sort by parsed version and return the original string of the highest
        versions.sort(key=lambda x: x[0], reverse=True)
        return versions[0][1]
