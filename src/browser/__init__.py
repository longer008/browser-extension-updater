# -*- coding: utf-8 -*-
"""
浏览器插件读取模块
Browser extension reading module.
"""

from .base import BrowserExtensionReader
from .chrome import ChromeExtensionReader
from .edge import EdgeExtensionReader

__all__ = ["BrowserExtensionReader", "ChromeExtensionReader", "EdgeExtensionReader"]
