# -*- coding: utf-8 -*-
"""
版本比较模块
Version comparison utilities for semantic versioning.
"""

from typing import Optional
from packaging.version import Version, InvalidVersion


class VersionComparator:
    """
    版本比较器类
    用于比较语义化版本号并判断是否需要更新。
    """
    
    @staticmethod
    def _normalize_version(version_str: str) -> str:
        """
        标准化版本号字符串，移除 'v' 或 'V' 前缀。
        
        Args:
            version_str: 版本号字符串，可能带有 'v' 前缀
            
        Returns:
            标准化后的版本号字符串
        """
        version_str = version_str.strip()
        if version_str.lower().startswith('v'):
            return version_str[1:]
        return version_str
    
    @staticmethod
    def _parse_version(version_str: str) -> Optional[Version]:
        """
        解析版本号字符串为 Version 对象。
        
        Args:
            version_str: 版本号字符串
            
        Returns:
            Version 对象，如果解析失败则返回 None
        """
        try:
            normalized = VersionComparator._normalize_version(version_str)
            return Version(normalized)
        except InvalidVersion:
            return None
    
    @staticmethod
    def compare(local: str, remote: str) -> int:
        """
        比较两个版本号。
        
        Args:
            local: 本地版本号字符串
            remote: 远程版本号字符串
            
        Returns:
            -1: 如果 local < remote（本地版本较旧）
             0: 如果 local == remote（版本相同）
             1: 如果 local > remote（本地版本较新）
             
        Raises:
            ValueError: 如果任一版本号无效
        """
        local_version = VersionComparator._parse_version(local)
        remote_version = VersionComparator._parse_version(remote)
        
        if local_version is None:
            raise ValueError(f"Invalid local version: {local}")
        if remote_version is None:
            raise ValueError(f"Invalid remote version: {remote}")
        
        if local_version < remote_version:
            return -1
        elif local_version > remote_version:
            return 1
        else:
            return 0
    
    @staticmethod
    def needs_update(local: str, remote: str) -> bool:
        """
        判断是否需要更新。
        
        根据正确性属性 P1：
        - 如果 local < remote，返回 True（需要更新）
        - 如果 local >= remote，返回 False（不需要更新）
        
        Args:
            local: 本地版本号字符串
            remote: 远程版本号字符串
            
        Returns:
            True: 如果需要更新（远程版本更新）
            False: 如果不需要更新（本地已是最新或更新）
            
        Raises:
            ValueError: 如果任一版本号无效
        """
        return VersionComparator.compare(local, remote) == -1
    
    @staticmethod
    def is_valid_version(version_str: str) -> bool:
        """
        检查版本号字符串是否有效。
        
        Args:
            version_str: 版本号字符串
            
        Returns:
            True: 如果版本号有效
            False: 如果版本号无效
        """
        return VersionComparator._parse_version(version_str) is not None
