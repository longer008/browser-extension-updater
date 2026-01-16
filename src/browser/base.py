# -*- coding: utf-8 -*-
"""
浏览器基类
Base class for browser extension readers.
"""

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Optional


class BrowserExtensionReader(ABC):
    """
    浏览器插件读取器抽象基类。
    
    Abstract base class for reading browser extension information.
    Subclasses should implement methods for specific browsers (Chrome, Edge, etc.).
    """
    
    @abstractmethod
    def get_extension_version(self, extension_id: str) -> Optional[str]:
        """
        获取已安装插件的版本号。
        
        Get the version number of an installed extension.
        
        Args:
            extension_id: The unique identifier of the browser extension.
        
        Returns:
            The version string of the installed extension, or None if the
            extension is not found or cannot be read.
        """
        pass
    
    @abstractmethod
    def get_extension_path(self, extension_id: str) -> Optional[Path]:
        """
        获取插件安装路径。
        
        Get the installation path of an extension.
        
        Args:
            extension_id: The unique identifier of the browser extension.
        
        Returns:
            The Path to the extension's installation directory, or None if
            the extension is not found.
        """
        pass
