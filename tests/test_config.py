# -*- coding: utf-8 -*-
"""
Tests for the config module.
"""

import json
import os
import tempfile
from pathlib import Path

import pytest
import yaml

from src.config import (
    Config,
    ConfigError,
    ConfigFileNotFoundError,
    ConfigParseError,
    ConfigValidationError,
    ExtensionConfig,
    Settings,
    load_config,
    load_and_validate_config,
    validate_config,
)


class TestLoadConfigJSON:
    """Tests for loading JSON configuration files."""

    def test_load_valid_json_config(self, tmp_path):
        """Test loading a valid JSON configuration file."""
        config_data = {
            "extensions": [
                {
                    "name": "Test Extension",
                    "extension_id": "abcdefghijklmnopqrstuvwxyz123456",
                    "github_repo": "owner/repo",
                    "asset_pattern": "*.crx",
                    "browser": "chrome"
                }
            ],
            "settings": {
                "download_dir": "./downloads",
                "github_token": "test_token",
                "check_interval_hours": 12,
                "auto_install": True
            }
        }
        
        config_file = tmp_path / "config.json"
        config_file.write_text(json.dumps(config_data), encoding="utf-8")
        
        config = load_config(str(config_file))
        
        assert isinstance(config, Config)
        assert len(config.extensions) == 1
        assert config.extensions[0].name == "Test Extension"
        assert config.extensions[0].extension_id == "abcdefghijklmnopqrstuvwxyz123456"
        assert config.extensions[0].github_repo == "owner/repo"
        assert config.extensions[0].asset_pattern == "*.crx"
        assert config.extensions[0].browser == "chrome"
        assert config.settings.download_dir == "./downloads"
        assert config.settings.github_token == "test_token"
        assert config.settings.check_interval_hours == 12
        assert config.settings.auto_install is True

    def test_load_json_with_default_browser(self, tmp_path):
        """Test that browser defaults to 'chrome' when not specified."""
        config_data = {
            "extensions": [
                {
                    "name": "Test Extension",
                    "extension_id": "test123",
                    "github_repo": "owner/repo",
                    "asset_pattern": "*.crx"
                }
            ]
        }
        
        config_file = tmp_path / "config.json"
        config_file.write_text(json.dumps(config_data), encoding="utf-8")
        
        config = load_config(str(config_file))
        
        assert config.extensions[0].browser == "chrome"

    def test_load_json_with_default_settings(self, tmp_path):
        """Test that settings use defaults when not specified."""
        config_data = {
            "extensions": []
        }
        
        config_file = tmp_path / "config.json"
        config_file.write_text(json.dumps(config_data), encoding="utf-8")
        
        config = load_config(str(config_file))
        
        assert config.settings.download_dir == "./downloads"
        assert config.settings.github_token == ""
        assert config.settings.check_interval_hours == 24
        assert config.settings.auto_install is False

    def test_load_json_ignores_underscore_fields(self, tmp_path):
        """Test that fields starting with underscore are ignored."""
        config_data = {
            "_comment": "This is a comment",
            "_help": {"field": "description"},
            "extensions": [],
            "settings": {}
        }
        
        config_file = tmp_path / "config.json"
        config_file.write_text(json.dumps(config_data), encoding="utf-8")
        
        config = load_config(str(config_file))
        
        assert isinstance(config, Config)
        assert len(config.extensions) == 0

    def test_load_json_multiple_extensions(self, tmp_path):
        """Test loading multiple extensions from JSON."""
        config_data = {
            "extensions": [
                {
                    "name": "Extension 1",
                    "extension_id": "id1",
                    "github_repo": "owner/repo1",
                    "asset_pattern": "*.crx"
                },
                {
                    "name": "Extension 2",
                    "extension_id": "id2",
                    "github_repo": "owner/repo2",
                    "asset_pattern": "*.zip",
                    "browser": "edge"
                }
            ]
        }
        
        config_file = tmp_path / "config.json"
        config_file.write_text(json.dumps(config_data), encoding="utf-8")
        
        config = load_config(str(config_file))
        
        assert len(config.extensions) == 2
        assert config.extensions[0].name == "Extension 1"
        assert config.extensions[1].name == "Extension 2"
        assert config.extensions[1].browser == "edge"


class TestLoadConfigYAML:
    """Tests for loading YAML configuration files."""

    def test_load_valid_yaml_config(self, tmp_path):
        """Test loading a valid YAML configuration file."""
        config_data = {
            "extensions": [
                {
                    "name": "Test Extension",
                    "extension_id": "test123",
                    "github_repo": "owner/repo",
                    "asset_pattern": "*.crx",
                    "browser": "chrome"
                }
            ],
            "settings": {
                "download_dir": "/custom/path",
                "github_token": "yaml_token",
                "check_interval_hours": 6,
                "auto_install": False
            }
        }
        
        config_file = tmp_path / "config.yaml"
        config_file.write_text(yaml.dump(config_data), encoding="utf-8")
        
        config = load_config(str(config_file))
        
        assert isinstance(config, Config)
        assert len(config.extensions) == 1
        assert config.extensions[0].name == "Test Extension"
        assert config.settings.download_dir == "/custom/path"
        assert config.settings.github_token == "yaml_token"

    def test_load_yml_extension(self, tmp_path):
        """Test loading a .yml file (alternative YAML extension)."""
        config_data = {
            "extensions": [
                {
                    "name": "YML Extension",
                    "extension_id": "yml123",
                    "github_repo": "owner/repo",
                    "asset_pattern": "*.crx"
                }
            ]
        }
        
        config_file = tmp_path / "config.yml"
        config_file.write_text(yaml.dump(config_data), encoding="utf-8")
        
        config = load_config(str(config_file))
        
        assert config.extensions[0].name == "YML Extension"

    def test_load_empty_yaml_file(self, tmp_path):
        """Test loading an empty YAML file returns default config."""
        config_file = tmp_path / "config.yaml"
        config_file.write_text("", encoding="utf-8")
        
        config = load_config(str(config_file))
        
        assert isinstance(config, Config)
        assert len(config.extensions) == 0


class TestLoadConfigErrors:
    """Tests for error handling in config loading."""

    def test_file_not_found(self):
        """Test that ConfigFileNotFoundError is raised for missing files."""
        with pytest.raises(ConfigFileNotFoundError) as exc_info:
            load_config("/nonexistent/path/config.json")
        
        assert "配置文件不存在" in str(exc_info.value)

    def test_directory_instead_of_file(self, tmp_path):
        """Test that ConfigFileNotFoundError is raised for directories."""
        with pytest.raises(ConfigFileNotFoundError) as exc_info:
            load_config(str(tmp_path))
        
        assert "路径不是一个文件" in str(exc_info.value)

    def test_unsupported_file_format(self, tmp_path):
        """Test that ConfigParseError is raised for unsupported formats."""
        config_file = tmp_path / "config.txt"
        config_file.write_text("{}", encoding="utf-8")
        
        with pytest.raises(ConfigParseError) as exc_info:
            load_config(str(config_file))
        
        assert "不支持的配置文件格式" in str(exc_info.value)

    def test_invalid_json_syntax(self, tmp_path):
        """Test that ConfigParseError is raised for invalid JSON."""
        config_file = tmp_path / "config.json"
        config_file.write_text("{invalid json}", encoding="utf-8")
        
        with pytest.raises(ConfigParseError) as exc_info:
            load_config(str(config_file))
        
        assert "JSON 解析错误" in str(exc_info.value)

    def test_invalid_yaml_syntax(self, tmp_path):
        """Test that ConfigParseError is raised for invalid YAML."""
        config_file = tmp_path / "config.yaml"
        config_file.write_text("invalid: yaml: content:", encoding="utf-8")
        
        with pytest.raises(ConfigParseError) as exc_info:
            load_config(str(config_file))
        
        assert "YAML 解析错误" in str(exc_info.value)

    def test_extensions_not_array(self, tmp_path):
        """Test that ConfigParseError is raised when extensions is not an array."""
        config_data = {"extensions": "not an array"}
        
        config_file = tmp_path / "config.json"
        config_file.write_text(json.dumps(config_data), encoding="utf-8")
        
        with pytest.raises(ConfigParseError) as exc_info:
            load_config(str(config_file))
        
        assert "extensions 必须是一个数组" in str(exc_info.value)

    def test_extension_not_object(self, tmp_path):
        """Test that ConfigParseError is raised when extension is not an object."""
        config_data = {"extensions": ["not an object"]}
        
        config_file = tmp_path / "config.json"
        config_file.write_text(json.dumps(config_data), encoding="utf-8")
        
        with pytest.raises(ConfigParseError) as exc_info:
            load_config(str(config_file))
        
        assert "extensions[0] 必须是一个对象" in str(exc_info.value)

    def test_missing_required_field(self, tmp_path):
        """Test that ConfigParseError is raised for missing required fields."""
        config_data = {
            "extensions": [
                {
                    "name": "Test",
                }
            ]
        }
        
        config_file = tmp_path / "config.json"
        config_file.write_text(json.dumps(config_data), encoding="utf-8")
        
        with pytest.raises(ConfigParseError) as exc_info:
            load_config(str(config_file))
        
        assert "缺少必填字段" in str(exc_info.value)

    def test_settings_not_object(self, tmp_path):
        """Test that ConfigParseError is raised when settings is not an object."""
        config_data = {
            "extensions": [],
            "settings": "not an object"
        }
        
        config_file = tmp_path / "config.json"
        config_file.write_text(json.dumps(config_data), encoding="utf-8")
        
        with pytest.raises(ConfigParseError) as exc_info:
            load_config(str(config_file))
        
        assert "settings 必须是一个对象" in str(exc_info.value)


class TestLoadExampleConfig:
    """Test loading the example configuration file."""

    def test_load_example_config(self):
        """Test that the example config file can be loaded successfully."""
        example_config_path = Path(__file__).parent.parent / "config.example.json"
        
        if example_config_path.exists():
            config = load_config(str(example_config_path))
            
            assert isinstance(config, Config)
            assert len(config.extensions) > 0
            
            # Verify first extension has all required fields
            first_ext = config.extensions[0]
            assert first_ext.name
            assert first_ext.extension_id
            assert first_ext.github_repo
            assert first_ext.asset_pattern



class TestValidateConfig:
    """Tests for configuration validation."""

    def test_valid_config_no_errors(self):
        """Test that a valid config returns no errors."""
        config = Config(
            extensions=[
                ExtensionConfig(
                    name="Test Extension",
                    extension_id="abcdefghijklmnopabcdefghijklmnop",
                    github_repo="owner/repo",
                    asset_pattern="*.crx",
                    browser="chrome"
                )
            ],
            settings=Settings(
                download_dir="./downloads",
                check_interval_hours=24,
                auto_install=False
            )
        )
        
        errors = validate_config(config)
        
        assert errors == []

    def test_valid_edge_extension(self):
        """Test that a valid Edge extension config returns no errors."""
        config = Config(
            extensions=[
                ExtensionConfig(
                    name="Edge Extension",
                    extension_id="abcdefghijklmnopabcdefghijklmnop",
                    github_repo="owner/repo",
                    asset_pattern="*.crx",
                    browser="edge"
                )
            ],
            settings=Settings()
        )
        
        errors = validate_config(config)
        
        assert errors == []


class TestValidateExtensionId:
    """Tests for extension_id validation."""

    def test_invalid_extension_id_too_short(self):
        """Test that extension_id that is too short is rejected."""
        config = Config(
            extensions=[
                ExtensionConfig(
                    name="Test",
                    extension_id="abc",
                    github_repo="owner/repo",
                    asset_pattern="*.crx",
                    browser="chrome"
                )
            ],
            settings=Settings()
        )
        
        errors = validate_config(config)
        
        assert len(errors) == 1
        assert "extension_id" in errors[0]
        assert "32 个小写字母" in errors[0]

    def test_invalid_extension_id_uppercase(self):
        """Test that extension_id with uppercase letters is rejected."""
        config = Config(
            extensions=[
                ExtensionConfig(
                    name="Test",
                    extension_id="ABCDEFGHIJKLMNOPABCDEFGHIJKLMNOP",
                    github_repo="owner/repo",
                    asset_pattern="*.crx",
                    browser="chrome"
                )
            ],
            settings=Settings()
        )
        
        errors = validate_config(config)
        
        assert len(errors) == 1
        assert "extension_id" in errors[0]

    def test_invalid_extension_id_invalid_chars(self):
        """Test that extension_id with invalid characters (q-z) is rejected."""
        config = Config(
            extensions=[
                ExtensionConfig(
                    name="Test",
                    extension_id="qrstuvwxyzqrstuvwxyzqrstuvwxyzqr",
                    github_repo="owner/repo",
                    asset_pattern="*.crx",
                    browser="chrome"
                )
            ],
            settings=Settings()
        )
        
        errors = validate_config(config)
        
        assert len(errors) == 1
        assert "extension_id" in errors[0]

    def test_empty_extension_id(self):
        """Test that empty extension_id is rejected."""
        config = Config(
            extensions=[
                ExtensionConfig(
                    name="Test",
                    extension_id="",
                    github_repo="owner/repo",
                    asset_pattern="*.crx",
                    browser="chrome"
                )
            ],
            settings=Settings()
        )
        
        errors = validate_config(config)
        
        assert any("extension_id 不能为空" in e for e in errors)


class TestValidateGithubRepo:
    """Tests for github_repo validation."""

    def test_valid_github_repo(self):
        """Test that valid github_repo formats are accepted."""
        valid_repos = [
            "owner/repo",
            "my-org/my-repo",
            "user123/project_name",
            "Org.Name/Repo.Name"
        ]
        
        for repo in valid_repos:
            config = Config(
                extensions=[
                    ExtensionConfig(
                        name="Test",
                        extension_id="abcdefghijklmnopabcdefghijklmnop",
                        github_repo=repo,
                        asset_pattern="*.crx",
                        browser="chrome"
                    )
                ],
                settings=Settings()
            )
            
            errors = validate_config(config)
            
            assert not any("github_repo" in e for e in errors), f"Repo '{repo}' should be valid"

    def test_invalid_github_repo_no_slash(self):
        """Test that github_repo without slash is rejected."""
        config = Config(
            extensions=[
                ExtensionConfig(
                    name="Test",
                    extension_id="abcdefghijklmnopabcdefghijklmnop",
                    github_repo="ownerrepo",
                    asset_pattern="*.crx",
                    browser="chrome"
                )
            ],
            settings=Settings()
        )
        
        errors = validate_config(config)
        
        assert any("github_repo" in e and "owner/repo" in e for e in errors)

    def test_invalid_github_repo_multiple_slashes(self):
        """Test that github_repo with multiple slashes is rejected."""
        config = Config(
            extensions=[
                ExtensionConfig(
                    name="Test",
                    extension_id="abcdefghijklmnopabcdefghijklmnop",
                    github_repo="owner/repo/extra",
                    asset_pattern="*.crx",
                    browser="chrome"
                )
            ],
            settings=Settings()
        )
        
        errors = validate_config(config)
        
        assert any("github_repo" in e for e in errors)

    def test_empty_github_repo(self):
        """Test that empty github_repo is rejected."""
        config = Config(
            extensions=[
                ExtensionConfig(
                    name="Test",
                    extension_id="abcdefghijklmnopabcdefghijklmnop",
                    github_repo="",
                    asset_pattern="*.crx",
                    browser="chrome"
                )
            ],
            settings=Settings()
        )
        
        errors = validate_config(config)
        
        assert any("github_repo 不能为空" in e for e in errors)


class TestValidateBrowser:
    """Tests for browser validation."""

    def test_valid_browsers(self):
        """Test that valid browser values are accepted."""
        for browser in ["chrome", "edge"]:
            config = Config(
                extensions=[
                    ExtensionConfig(
                        name="Test",
                        extension_id="abcdefghijklmnopabcdefghijklmnop",
                        github_repo="owner/repo",
                        asset_pattern="*.crx",
                        browser=browser
                    )
                ],
                settings=Settings()
            )
            
            errors = validate_config(config)
            
            assert not any("browser" in e for e in errors)

    def test_invalid_browser(self):
        """Test that invalid browser value is rejected."""
        config = Config(
            extensions=[
                ExtensionConfig(
                    name="Test",
                    extension_id="abcdefghijklmnopabcdefghijklmnop",
                    github_repo="owner/repo",
                    asset_pattern="*.crx",
                    browser="firefox"
                )
            ],
            settings=Settings()
        )
        
        errors = validate_config(config)
        
        assert any("browser" in e and "不支持" in e for e in errors)

    def test_empty_browser(self):
        """Test that empty browser is rejected."""
        config = Config(
            extensions=[
                ExtensionConfig(
                    name="Test",
                    extension_id="abcdefghijklmnopabcdefghijklmnop",
                    github_repo="owner/repo",
                    asset_pattern="*.crx",
                    browser=""
                )
            ],
            settings=Settings()
        )
        
        errors = validate_config(config)
        
        assert any("browser 不能为空" in e for e in errors)


class TestValidateAssetPattern:
    """Tests for asset_pattern validation."""

    def test_valid_asset_patterns(self):
        """Test that valid asset patterns are accepted."""
        valid_patterns = ["*.crx", "*.zip", "extension-*.crx", "release.zip"]
        
        for pattern in valid_patterns:
            config = Config(
                extensions=[
                    ExtensionConfig(
                        name="Test",
                        extension_id="abcdefghijklmnopabcdefghijklmnop",
                        github_repo="owner/repo",
                        asset_pattern=pattern,
                        browser="chrome"
                    )
                ],
                settings=Settings()
            )
            
            errors = validate_config(config)
            
            assert not any("asset_pattern" in e for e in errors)

    def test_empty_asset_pattern(self):
        """Test that empty asset_pattern is rejected."""
        config = Config(
            extensions=[
                ExtensionConfig(
                    name="Test",
                    extension_id="abcdefghijklmnopabcdefghijklmnop",
                    github_repo="owner/repo",
                    asset_pattern="",
                    browser="chrome"
                )
            ],
            settings=Settings()
        )
        
        errors = validate_config(config)
        
        assert any("asset_pattern 不能为空" in e for e in errors)

    def test_whitespace_asset_pattern(self):
        """Test that whitespace-only asset_pattern is rejected."""
        config = Config(
            extensions=[
                ExtensionConfig(
                    name="Test",
                    extension_id="abcdefghijklmnopabcdefghijklmnop",
                    github_repo="owner/repo",
                    asset_pattern="   ",
                    browser="chrome"
                )
            ],
            settings=Settings()
        )
        
        errors = validate_config(config)
        
        assert any("asset_pattern 不能为空白字符串" in e for e in errors)


class TestValidateSettings:
    """Tests for settings validation."""

    def test_valid_settings(self):
        """Test that valid settings return no errors."""
        config = Config(
            extensions=[],
            settings=Settings(
                download_dir="./downloads",
                check_interval_hours=24,
                auto_install=False
            )
        )
        
        errors = validate_config(config)
        
        assert errors == []

    def test_empty_download_dir(self):
        """Test that empty download_dir is rejected."""
        config = Config(
            extensions=[],
            settings=Settings(
                download_dir="",
                check_interval_hours=24,
                auto_install=False
            )
        )
        
        errors = validate_config(config)
        
        assert any("download_dir 不能为空" in e for e in errors)

    def test_zero_check_interval(self):
        """Test that zero check_interval_hours is rejected."""
        config = Config(
            extensions=[],
            settings=Settings(
                download_dir="./downloads",
                check_interval_hours=0,
                auto_install=False
            )
        )
        
        errors = validate_config(config)
        
        assert any("check_interval_hours 必须是正整数" in e for e in errors)

    def test_negative_check_interval(self):
        """Test that negative check_interval_hours is rejected."""
        config = Config(
            extensions=[],
            settings=Settings(
                download_dir="./downloads",
                check_interval_hours=-5,
                auto_install=False
            )
        )
        
        errors = validate_config(config)
        
        assert any("check_interval_hours 必须是正整数" in e for e in errors)


class TestMultipleValidationErrors:
    """Tests for multiple validation errors."""

    def test_multiple_errors_in_single_extension(self):
        """Test that multiple errors in a single extension are all reported."""
        config = Config(
            extensions=[
                ExtensionConfig(
                    name="Test",
                    extension_id="invalid",
                    github_repo="invalid",
                    asset_pattern="",
                    browser="firefox"
                )
            ],
            settings=Settings()
        )
        
        errors = validate_config(config)
        
        # Should have errors for github_repo, asset_pattern, and browser
        # Note: extension_id validation is skipped when browser is invalid
        assert len(errors) >= 3

    def test_multiple_extensions_with_errors(self):
        """Test that errors from multiple extensions are all reported."""
        config = Config(
            extensions=[
                ExtensionConfig(
                    name="Extension 1",
                    extension_id="invalid1",
                    github_repo="owner/repo",
                    asset_pattern="*.crx",
                    browser="chrome"
                ),
                ExtensionConfig(
                    name="Extension 2",
                    extension_id="invalid2",
                    github_repo="owner/repo",
                    asset_pattern="*.crx",
                    browser="chrome"
                )
            ],
            settings=Settings()
        )
        
        errors = validate_config(config)
        
        # Should have errors for both extensions
        assert any("extensions[0]" in e for e in errors)
        assert any("extensions[1]" in e for e in errors)


class TestConfigValidationError:
    """Tests for ConfigValidationError exception."""

    def test_config_validation_error_message(self):
        """Test that ConfigValidationError has proper message format."""
        errors = ["Error 1", "Error 2"]
        exc = ConfigValidationError(errors)
        
        assert exc.errors == errors
        assert "配置验证失败" in str(exc)
        assert "Error 1" in str(exc)
        assert "Error 2" in str(exc)


class TestLoadAndValidateConfig:
    """Tests for load_and_validate_config function."""

    def test_load_and_validate_valid_config(self, tmp_path):
        """Test loading and validating a valid config file."""
        config_data = {
            "extensions": [
                {
                    "name": "Test Extension",
                    "extension_id": "abcdefghijklmnopabcdefghijklmnop",
                    "github_repo": "owner/repo",
                    "asset_pattern": "*.crx",
                    "browser": "chrome"
                }
            ],
            "settings": {
                "download_dir": "./downloads",
                "check_interval_hours": 24,
                "auto_install": False
            }
        }
        
        config_file = tmp_path / "config.json"
        config_file.write_text(json.dumps(config_data), encoding="utf-8")
        
        config = load_and_validate_config(str(config_file))
        
        assert isinstance(config, Config)
        assert len(config.extensions) == 1

    def test_load_and_validate_invalid_config(self, tmp_path):
        """Test that load_and_validate_config raises ConfigValidationError for invalid config."""
        config_data = {
            "extensions": [
                {
                    "name": "Test Extension",
                    "extension_id": "invalid",
                    "github_repo": "invalid",
                    "asset_pattern": "",
                    "browser": "firefox"
                }
            ]
        }
        
        config_file = tmp_path / "config.json"
        config_file.write_text(json.dumps(config_data), encoding="utf-8")
        
        with pytest.raises(ConfigValidationError) as exc_info:
            load_and_validate_config(str(config_file))
        
        # Should have errors for github_repo, asset_pattern, and browser
        # Note: extension_id validation is skipped when browser is invalid
        assert len(exc_info.value.errors) >= 3

    def test_load_and_validate_file_not_found(self):
        """Test that load_and_validate_config raises ConfigFileNotFoundError for missing files."""
        with pytest.raises(ConfigFileNotFoundError):
            load_and_validate_config("/nonexistent/config.json")
