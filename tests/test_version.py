# -*- coding: utf-8 -*-
"""
Tests for the version comparison module.
"""

import pytest
from src.updater.version import VersionComparator


class TestVersionComparator:
    """Tests for VersionComparator class."""

    def test_compare_equal_versions(self):
        """Test comparing equal versions."""
        assert VersionComparator.compare("1.0.0", "1.0.0") == 0
        assert VersionComparator.compare("2.1.3", "2.1.3") == 0

    def test_compare_local_older(self):
        """Test when local version is older."""
        assert VersionComparator.compare("1.0.0", "1.0.1") == -1
        assert VersionComparator.compare("1.0.0", "1.1.0") == -1
        assert VersionComparator.compare("1.0.0", "2.0.0") == -1

    def test_compare_local_newer(self):
        """Test when local version is newer."""
        assert VersionComparator.compare("1.0.1", "1.0.0") == 1
        assert VersionComparator.compare("1.1.0", "1.0.0") == 1
        assert VersionComparator.compare("2.0.0", "1.0.0") == 1

    def test_compare_with_v_prefix(self):
        """Test comparing versions with 'v' prefix."""
        assert VersionComparator.compare("v1.0.0", "1.0.0") == 0
        assert VersionComparator.compare("1.0.0", "v1.0.0") == 0
        assert VersionComparator.compare("v1.0.0", "v1.0.1") == -1

    def test_needs_update_true(self):
        """Test needs_update returns True when update is needed."""
        assert VersionComparator.needs_update("1.0.0", "1.0.1") is True
        assert VersionComparator.needs_update("1.0.0", "2.0.0") is True

    def test_needs_update_false(self):
        """Test needs_update returns False when no update is needed."""
        assert VersionComparator.needs_update("1.0.0", "1.0.0") is False
        assert VersionComparator.needs_update("1.0.1", "1.0.0") is False

    def test_is_valid_version(self):
        """Test version validation."""
        assert VersionComparator.is_valid_version("1.0.0") is True
        assert VersionComparator.is_valid_version("v1.0.0") is True
        assert VersionComparator.is_valid_version("invalid") is False

    def test_invalid_version_raises_error(self):
        """Test that invalid versions raise ValueError."""
        with pytest.raises(ValueError):
            VersionComparator.compare("invalid", "1.0.0")
        with pytest.raises(ValueError):
            VersionComparator.compare("1.0.0", "invalid")
