# -*- coding: utf-8 -*-
"""
插件安装器
Extension installer for installing downloaded extensions.
"""

import shutil
import zipfile
from pathlib import Path
from typing import Optional


class InstallError(Exception):
    """安装错误"""
    def __init__(self, message: str, path: Optional[Path] = None):
        self.message = message
        self.path = path
        super().__init__(f"{message}: {path}" if path else message)


class Installer:
    """插件安装器"""
    
    def extract_zip(self, zip_path: Path, dest_dir: Path) -> Path:
        """解压 zip 文件到指定目录"""
        if not zip_path.exists():
            raise InstallError("Zip 文件不存在", zip_path)
        
        if not zip_path.is_file():
            raise InstallError("路径不是文件", zip_path)
        
        if not zipfile.is_zipfile(zip_path):
            raise InstallError("文件不是有效的 zip 压缩包", zip_path)
        
        try:
            dest_dir.mkdir(parents=True, exist_ok=True)
        except OSError as e:
            raise InstallError(f"无法创建目标目录: {e}", dest_dir)
        
        try:
            with zipfile.ZipFile(zip_path, 'r') as zip_ref:
                bad_file = zip_ref.testzip()
                if bad_file is not None:
                    raise InstallError(f"压缩包中存在损坏的文件: {bad_file}", zip_path)
                zip_ref.extractall(dest_dir)
        except zipfile.BadZipFile as e:
            raise InstallError(f"无效的 zip 文件: {e}", zip_path)
        except OSError as e:
            raise InstallError(f"解压失败: {e}", zip_path)
        
        return dest_dir

    def copy_to_extension_dir(
        self, source_dir: Path, extension_dir: Path, version: str
    ) -> Path:
        """复制插件文件到浏览器扩展目录
        
        Args:
            source_dir: 源目录（解压后的插件文件）
            extension_dir: 浏览器扩展目录（如 Chrome Extensions 目录下的插件 ID 目录）
            version: 版本号，用于创建版本子目录
            
        Returns:
            安装后的插件目录路径
        """
        dest_dir = extension_dir / version
        
        try:
            dest_dir.mkdir(parents=True, exist_ok=True)
        except OSError as e:
            raise InstallError(f"无法创建扩展目录: {e}", dest_dir)
        
        try:
            # 复制所有文件到目标目录
            for item in source_dir.iterdir():
                dest_item = dest_dir / item.name
                if item.is_dir():
                    shutil.copytree(item, dest_item, dirs_exist_ok=True)
                else:
                    shutil.copy2(item, dest_item)
        except OSError as e:
            raise InstallError(f"复制文件失败: {e}", source_dir)
        
        return dest_dir
    
    def _find_extension_root(self, extracted_dir: Path) -> Path:
        """
        查找解压后的扩展根目录
        
        有些 zip 文件解压后会有一个版本号目录（如 3.5.0/），
        需要找到包含 manifest.json 的目录作为扩展根目录。
        
        Args:
            extracted_dir: 解压后的目录
            
        Returns:
            扩展根目录路径
        """
        # 如果当前目录有 manifest.json，直接返回
        if (extracted_dir / "manifest.json").exists():
            return extracted_dir
        
        # 查找子目录中的 manifest.json
        for item in extracted_dir.iterdir():
            if item.is_dir():
                if (item / "manifest.json").exists():
                    return item
                # 再深入一层查找
                for subitem in item.iterdir():
                    if subitem.is_dir() and (subitem / "manifest.json").exists():
                        return subitem
        
        # 没找到，返回原目录
        return extracted_dir
    
    def install_extension(
        self,
        zip_path: Path,
        extension_dir: Path,
        version: str,
        temp_dir: Optional[Path] = None
    ) -> Path:
        """安装插件（解压并复制到扩展目录）
        
        会自动识别 zip 中的版本目录，将扩展文件复制到目标目录。
        
        Args:
            zip_path: 下载的 zip 文件路径
            extension_dir: 目标扩展目录（自定义路径时直接复制到此目录）
            version: 版本号
            temp_dir: 临时解压目录
            
        Returns:
            安装后的插件目录路径
        """
        if temp_dir is None:
            temp_dir = zip_path.parent / f"_temp_{zip_path.stem}"
        
        try:
            # 解压到临时目录
            self.extract_zip(zip_path, temp_dir)
            
            # 找到扩展根目录（可能在版本号子目录中）
            source_dir = self._find_extension_root(temp_dir)
            
            # 确保目标目录存在
            extension_dir.mkdir(parents=True, exist_ok=True)
            
            # 清空目标目录中的旧文件（保留目录本身）
            for item in extension_dir.iterdir():
                if item.is_dir():
                    shutil.rmtree(item)
                else:
                    item.unlink()
            
            # 复制所有文件到目标目录
            for item in source_dir.iterdir():
                dest_item = extension_dir / item.name
                if item.is_dir():
                    shutil.copytree(item, dest_item, dirs_exist_ok=True)
                else:
                    shutil.copy2(item, dest_item)
            
            return extension_dir
        finally:
            # 清理临时目录
            if temp_dir.exists():
                try:
                    shutil.rmtree(temp_dir)
                except OSError:
                    pass

    def get_install_instructions(self, browser: str = "chrome") -> str:
        """获取安装后的提示信息
        
        Args:
            browser: 浏览器类型 ("chrome" 或 "edge")
            
        Returns:
            安装提示信息字符串
        """
        if browser.lower() == "chrome":
            return """
插件已下载并解压到扩展目录。

请按以下步骤完成安装：
1. 打开 Chrome 浏览器
2. 在地址栏输入 chrome://extensions/
3. 开启右上角的"开发者模式"
4. 点击"加载已解压的扩展程序"
5. 选择插件所在目录
6. 完成后请刷新扩展页面或重启浏览器
"""
        elif browser.lower() == "edge":
            return """
插件已下载并解压到扩展目录。

请按以下步骤完成安装：
1. 打开 Edge 浏览器
2. 在地址栏输入 edge://extensions/
3. 开启左下角的"开发人员模式"
4. 点击"加载解压缩的扩展"
5. 选择插件所在目录
6. 完成后请刷新扩展页面或重启浏览器
"""
        else:
            return f"不支持的浏览器类型: {browser}"
