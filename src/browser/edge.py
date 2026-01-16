# -*- coding: utf-8 -*-
"""
Edge 插件检测模块
Edge extension detection module.
"""

import os
from pathlib import Path
from typing import Optional, List

from .chrome import ChromeExtensionReader


class EdgeExtensionReader(ChromeExtensionReader):
    """
    Edge 浏览器插件读取器。
    
    继承自 ChromeExtensionReader，支持多个 Profile。
    """
    
    def __init__(self, extensions_dir: Optional[Path] = None, profile: Optional[str] = None):
        """
        初始化 Edge 插件读取器。
        
        Args:
            extensions_dir: 自定义插件目录路径
            profile: Profile 名称
        """
        self._custom_dir = extensions_dir
        self._profile = profile
        self._extensions_dir = extensions_dir or self._find_extensions_dir()
    
    def _get_user_data_dir(self) -> Path:
        """获取 Edge User Data 目录"""
        local_app_data = os.environ.get('LOCALAPPDATA')
        if not local_app_data:
            raise OSError("LOCALAPPDATA environment variable is not set")
        return Path(local_app_data) / "Microsoft" / "Edge" / "User Data"
    
    def _get_default_extensions_dir(self) -> Path:
        """获取默认插件目录"""
        return self._find_extensions_dir()
    
    def _get_default_edge_extensions_dir(self) -> Path:
        """兼容旧代码"""
        return self._find_extensions_dir()
