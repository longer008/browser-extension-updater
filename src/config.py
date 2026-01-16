# -*- coding: utf-8 -*-
"""
配置管理模块
Configuration management for the browser extension updater.
"""

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml


import re


class ConfigError(Exception):
    """配置相关错误的基类"""
    pass


class ConfigFileNotFoundError(ConfigError):
    """配置文件未找到错误"""
    pass


class ConfigParseError(ConfigError):
    """配置文件解析错误"""
    pass


class ConfigValidationError(ConfigError):
    """配置验证错误
    
    当配置值不符合预期格式或约束时抛出此异常。
    
    Attributes:
        errors: 验证错误列表
    """
    def __init__(self, errors: List[str]):
        self.errors = errors
        message = "配置验证失败:\n" + "\n".join(f"  - {e}" for e in errors)
        super().__init__(message)


@dataclass
class ExtensionConfig:
    """浏览器插件配置类
    
    Attributes:
        name: 插件名称
        extension_id: 浏览器插件 ID
        github_repo: GitHub 仓库 (owner/repo)
        asset_pattern: Release 资源文件匹配模式
        browser: 目标浏览器，默认为 "chrome"
    """
    name: str
    extension_id: str
    github_repo: str
    asset_pattern: str
    browser: str = "chrome"
    custom_path: str = ""  # 自定义扩展路径（用于解压缩加载的扩展）


@dataclass
class Settings:
    """全局设置类
    
    Attributes:
        download_dir: 下载目录，默认为 "./downloads"
        github_token: GitHub API Token，默认为空字符串
        check_interval_hours: 检查间隔（小时），默认为 24
        auto_install: 是否自动安装，默认为 False
        proxy: HTTP/HTTPS 代理地址，如 "http://127.0.0.1:7890"
        timeout: 网络请求超时时间（秒），默认为 20
        chrome_profile: Chrome Profile 名称，为空时自动检测
        edge_profile: Edge Profile 名称，为空时自动检测
        webdav_url: WebDAV 服务器地址
        webdav_username: WebDAV 用户名
        webdav_password: WebDAV 密码
    """
    download_dir: str = "./downloads"
    github_token: str = ""
    check_interval_hours: int = 24
    auto_install: bool = False
    proxy: str = ""
    timeout: int = 20
    chrome_profile: str = ""
    edge_profile: str = ""
    webdav_url: str = ""
    webdav_username: str = ""
    webdav_password: str = ""


@dataclass
class Config:
    """主配置类，包含插件配置列表和全局设置
    
    Attributes:
        extensions: 插件配置列表
        settings: 全局设置
    """
    extensions: List[ExtensionConfig] = field(default_factory=list)
    settings: Settings = field(default_factory=Settings)


def _parse_extension_config(data: Dict[str, Any]) -> ExtensionConfig:
    """解析单个插件配置
    
    Args:
        data: 插件配置字典
        
    Returns:
        ExtensionConfig 实例
        
    Raises:
        ConfigParseError: 当必填字段缺失时
    """
    required_fields = ["name", "extension_id", "github_repo", "asset_pattern"]
    
    for field_name in required_fields:
        if field_name not in data:
            raise ConfigParseError(f"插件配置缺少必填字段: {field_name}")
    
    return ExtensionConfig(
        name=data["name"],
        extension_id=data["extension_id"],
        github_repo=data["github_repo"],
        asset_pattern=data["asset_pattern"],
        browser=data.get("browser", "chrome"),
        custom_path=data.get("custom_path", "")
    )


def _parse_settings(data: Optional[Dict[str, Any]]) -> Settings:
    """解析全局设置
    
    Args:
        data: 设置配置字典，可以为 None
        
    Returns:
        Settings 实例
    """
    if data is None:
        return Settings()
    
    return Settings(
        download_dir=data.get("download_dir", "./downloads"),
        github_token=data.get("github_token", ""),
        check_interval_hours=data.get("check_interval_hours", 24),
        auto_install=data.get("auto_install", False),
        proxy=data.get("proxy", ""),
        timeout=data.get("timeout", 20),
        chrome_profile=data.get("chrome_profile", ""),
        edge_profile=data.get("edge_profile", ""),
        webdav_url=data.get("webdav_url", ""),
        webdav_username=data.get("webdav_username", ""),
        webdav_password=data.get("webdav_password", "")
    )


def _parse_config_data(data: Dict[str, Any]) -> Config:
    """解析配置数据字典为 Config 对象
    
    Args:
        data: 配置数据字典
        
    Returns:
        Config 实例
        
    Raises:
        ConfigParseError: 当配置格式不正确时
    """
    # 过滤掉以下划线开头的注释字段
    filtered_data = {k: v for k, v in data.items() if not k.startswith("_")}
    
    # 解析 extensions 数组
    extensions_data = filtered_data.get("extensions", [])
    if not isinstance(extensions_data, list):
        raise ConfigParseError("extensions 必须是一个数组")
    
    extensions = []
    for i, ext_data in enumerate(extensions_data):
        if not isinstance(ext_data, dict):
            raise ConfigParseError(f"extensions[{i}] 必须是一个对象")
        try:
            extensions.append(_parse_extension_config(ext_data))
        except ConfigParseError as e:
            raise ConfigParseError(f"extensions[{i}] 解析失败: {e}")
    
    # 解析 settings 对象
    settings_data = filtered_data.get("settings")
    if settings_data is not None and not isinstance(settings_data, dict):
        raise ConfigParseError("settings 必须是一个对象")
    
    settings = _parse_settings(settings_data)
    
    return Config(extensions=extensions, settings=settings)


def _load_json_file(file_path: Path) -> Dict[str, Any]:
    """加载 JSON 配置文件
    
    Args:
        file_path: 文件路径
        
    Returns:
        解析后的字典
        
    Raises:
        ConfigParseError: 当 JSON 解析失败时
    """
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            return json.load(f)
    except json.JSONDecodeError as e:
        raise ConfigParseError(f"JSON 解析错误: {e}")


def _load_yaml_file(file_path: Path) -> Dict[str, Any]:
    """加载 YAML 配置文件
    
    Args:
        file_path: 文件路径
        
    Returns:
        解析后的字典
        
    Raises:
        ConfigParseError: 当 YAML 解析失败时
    """
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f)
            # yaml.safe_load 可能返回 None（空文件）
            if data is None:
                return {}
            if not isinstance(data, dict):
                raise ConfigParseError("YAML 配置文件根元素必须是一个对象")
            return data
    except yaml.YAMLError as e:
        raise ConfigParseError(f"YAML 解析错误: {e}")


def load_config(config_path: str) -> Config:
    """加载配置文件
    
    支持 JSON (.json) 和 YAML (.yaml, .yml) 格式的配置文件。
    
    Args:
        config_path: 配置文件路径
        
    Returns:
        Config 实例
        
    Raises:
        ConfigFileNotFoundError: 当配置文件不存在时
        ConfigParseError: 当配置文件格式不正确或解析失败时
        
    Example:
        >>> config = load_config("config.json")
        >>> print(config.extensions[0].name)
        'uBlock Origin'
    """
    file_path = Path(config_path)
    
    # 检查文件是否存在
    if not file_path.exists():
        raise ConfigFileNotFoundError(f"配置文件不存在: {config_path}")
    
    if not file_path.is_file():
        raise ConfigFileNotFoundError(f"路径不是一个文件: {config_path}")
    
    # 根据文件扩展名选择解析方式
    suffix = file_path.suffix.lower()
    
    if suffix == ".json":
        data = _load_json_file(file_path)
    elif suffix in (".yaml", ".yml"):
        data = _load_yaml_file(file_path)
    else:
        raise ConfigParseError(
            f"不支持的配置文件格式: {suffix}，支持的格式: .json, .yaml, .yml"
        )
    
    return _parse_config_data(data)


# 验证相关的正则表达式
# Chrome 扩展 ID: 32 个小写字母 (a-p)
# 实际上 Chrome 扩展 ID 使用 base16 编码的 a-p 字符
CHROME_EXTENSION_ID_PATTERN = re.compile(r'^[a-p]{32}$')

# GitHub 仓库格式: owner/repo
GITHUB_REPO_PATTERN = re.compile(r'^[a-zA-Z0-9_.-]+/[a-zA-Z0-9_.-]+$')

# 支持的浏览器列表
SUPPORTED_BROWSERS = {"chrome", "edge"}


def _validate_extension_id(extension_id: str, browser: str) -> Optional[str]:
    """验证扩展 ID 格式
    
    Args:
        extension_id: 扩展 ID
        browser: 浏览器类型
        
    Returns:
        验证错误信息，如果验证通过则返回 None
    """
    if not extension_id:
        return "extension_id 不能为空"
    
    if browser == "chrome":
        if not CHROME_EXTENSION_ID_PATTERN.match(extension_id):
            return (
                f"extension_id '{extension_id}' 格式无效，"
                "Chrome 扩展 ID 应为 32 个小写字母 (a-p)"
            )
    elif browser == "edge":
        # Edge 使用与 Chrome 相同的扩展 ID 格式
        if not CHROME_EXTENSION_ID_PATTERN.match(extension_id):
            return (
                f"extension_id '{extension_id}' 格式无效，"
                "Edge 扩展 ID 应为 32 个小写字母 (a-p)"
            )
    
    return None


def _validate_github_repo(github_repo: str) -> Optional[str]:
    """验证 GitHub 仓库格式
    
    Args:
        github_repo: GitHub 仓库地址
        
    Returns:
        验证错误信息，如果验证通过则返回 None
    """
    if not github_repo:
        return "github_repo 不能为空"
    
    if not GITHUB_REPO_PATTERN.match(github_repo):
        return (
            f"github_repo '{github_repo}' 格式无效，"
            "应为 'owner/repo' 格式"
        )
    
    return None


def _validate_browser(browser: str) -> Optional[str]:
    """验证浏览器类型
    
    Args:
        browser: 浏览器类型
        
    Returns:
        验证错误信息，如果验证通过则返回 None
    """
    if not browser:
        return "browser 不能为空"
    
    if browser not in SUPPORTED_BROWSERS:
        return (
            f"browser '{browser}' 不支持，"
            f"支持的浏览器: {', '.join(sorted(SUPPORTED_BROWSERS))}"
        )
    
    return None


def _validate_asset_pattern(asset_pattern: str) -> Optional[str]:
    """验证资源文件匹配模式
    
    Args:
        asset_pattern: 资源文件匹配模式
        
    Returns:
        验证错误信息，如果验证通过则返回 None
    """
    if not asset_pattern:
        return "asset_pattern 不能为空"
    
    if not asset_pattern.strip():
        return "asset_pattern 不能为空白字符串"
    
    return None


def _validate_extension_config(ext_config: ExtensionConfig, index: int) -> List[str]:
    """验证单个扩展配置
    
    Args:
        ext_config: 扩展配置
        index: 扩展在列表中的索引
        
    Returns:
        验证错误列表
    """
    errors = []
    prefix = f"extensions[{index}]"
    
    # 验证 browser（先验证，因为 extension_id 验证依赖它）
    browser_error = _validate_browser(ext_config.browser)
    if browser_error:
        errors.append(f"{prefix}.{browser_error}")
    
    # 验证 extension_id
    ext_id_error = _validate_extension_id(ext_config.extension_id, ext_config.browser)
    if ext_id_error:
        errors.append(f"{prefix}.{ext_id_error}")
    
    # 验证 github_repo
    repo_error = _validate_github_repo(ext_config.github_repo)
    if repo_error:
        errors.append(f"{prefix}.{repo_error}")
    
    # 验证 asset_pattern
    pattern_error = _validate_asset_pattern(ext_config.asset_pattern)
    if pattern_error:
        errors.append(f"{prefix}.{pattern_error}")
    
    return errors


def _validate_settings(settings: Settings) -> List[str]:
    """验证全局设置
    
    Args:
        settings: 全局设置
        
    Returns:
        验证错误列表
    """
    errors = []
    
    # 验证 download_dir
    if not settings.download_dir:
        errors.append("settings.download_dir 不能为空")
    elif not isinstance(settings.download_dir, str):
        errors.append("settings.download_dir 必须是字符串")
    
    # 验证 check_interval_hours
    if not isinstance(settings.check_interval_hours, int):
        errors.append("settings.check_interval_hours 必须是整数")
    elif settings.check_interval_hours <= 0:
        errors.append(
            f"settings.check_interval_hours 必须是正整数，"
            f"当前值: {settings.check_interval_hours}"
        )
    
    # 验证 auto_install
    if not isinstance(settings.auto_install, bool):
        errors.append("settings.auto_install 必须是布尔值")
    
    return errors


def validate_config(config: Config) -> List[str]:
    """验证配置对象
    
    检查配置中的所有值是否符合预期格式和约束。
    
    Args:
        config: 要验证的配置对象
        
    Returns:
        验证错误/警告列表，如果配置有效则返回空列表
        
    Example:
        >>> config = load_config("config.json")
        >>> errors = validate_config(config)
        >>> if errors:
        ...     for error in errors:
        ...         print(f"验证错误: {error}")
    """
    errors = []
    
    # 验证每个扩展配置
    for i, ext_config in enumerate(config.extensions):
        errors.extend(_validate_extension_config(ext_config, i))
    
    # 验证全局设置
    errors.extend(_validate_settings(config.settings))
    
    return errors


def load_and_validate_config(config_path: str) -> Config:
    """加载并验证配置文件
    
    这是一个便捷函数，结合了 load_config 和 validate_config。
    如果验证失败，将抛出 ConfigValidationError。
    
    Args:
        config_path: 配置文件路径
        
    Returns:
        验证通过的 Config 实例
        
    Raises:
        ConfigFileNotFoundError: 当配置文件不存在时
        ConfigParseError: 当配置文件格式不正确或解析失败时
        ConfigValidationError: 当配置验证失败时
        
    Example:
        >>> config = load_and_validate_config("config.json")
    """
    config = load_config(config_path)
    errors = validate_config(config)
    
    if errors:
        raise ConfigValidationError(errors)
    
    return config
