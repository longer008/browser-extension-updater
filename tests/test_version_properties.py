# -*- coding: utf-8 -*-
"""
Property-based tests for the version comparison module.

**Validates: Requirements 3.1**
- 能够正确比较语义化版本号（如 1.0.0 < 1.0.1 < 1.1.0 < 2.0.0）

**Validates: Design P1**
对于任意两个有效的语义化版本号 v1 和 v2：
- 如果 v1 < v2，则 `needs_update(v1, v2)` 返回 True
- 如果 v1 >= v2，则 `needs_update(v1, v2)` 返回 False
"""

import pytest
from hypothesis import given, strategies as st

from src.updater.version import VersionComparator


# Strategy for generating valid semantic version components
version_component = st.integers(min_value=0, max_value=999)


@st.composite
def semantic_version(draw):
    """Generate a valid semantic version string."""
    major = draw(version_component)
    minor = draw(version_component)
    patch = draw(version_component)
    return f"{major}.{minor}.{patch}"


@st.composite
def semantic_version_with_prefix(draw):
    """Generate a semantic version with optional 'v' prefix."""
    version = draw(semantic_version())
    prefix = draw(st.sampled_from(["", "v", "V"]))
    return prefix + version


class TestVersionComparisonProperties:
    """Property-based tests for version comparison."""

    @given(v=semantic_version())
    def test_compare_reflexive(self, v: str):
        """Property: compare(v, v) == 0 for any valid version."""
        assert VersionComparator.compare(v, v) == 0

    @given(v1=semantic_version(), v2=semantic_version())
    def test_compare_antisymmetric(self, v1: str, v2: str):
        """Property: compare(v1, v2) == -compare(v2, v1)."""
        result1 = VersionComparator.compare(v1, v2)
        result2 = VersionComparator.compare(v2, v1)
        assert result1 == -result2

    @given(v1=semantic_version(), v2=semantic_version())
    def test_needs_update_consistency(self, v1: str, v2: str):
        """Property: needs_update is consistent with compare."""
        compare_result = VersionComparator.compare(v1, v2)
        needs_update = VersionComparator.needs_update(v1, v2)
        
        if compare_result < 0:
            assert needs_update is True
        else:
            assert needs_update is False

    @given(v=semantic_version_with_prefix())
    def test_prefix_normalization(self, v: str):
        """Property: Version with prefix equals version without prefix."""
        normalized = v.lstrip("vV")
        assert VersionComparator.compare(v, normalized) == 0


    @given(
        major1=version_component,
        minor1=version_component,
        patch1=version_component,
        major2=version_component,
        minor2=version_component,
        patch2=version_component
    )
    def test_semantic_ordering(
        self, major1, minor1, patch1, major2, minor2, patch2
    ):
        """Property: Semantic version ordering is correct."""
        v1 = f"{major1}.{minor1}.{patch1}"
        v2 = f"{major2}.{minor2}.{patch2}"
        
        result = VersionComparator.compare(v1, v2)
        
        t1 = (major1, minor1, patch1)
        t2 = (major2, minor2, patch2)
        
        if t1 < t2:
            assert result == -1
        elif t1 > t2:
            assert result == 1
        else:
            assert result == 0

    @given(v=semantic_version())
    def test_valid_version_is_valid(self, v: str):
        """Property: Generated semantic versions are valid."""
        assert VersionComparator.is_valid_version(v) is True

    @given(v1=semantic_version(), v2=semantic_version())
    def test_needs_update_not_both_directions(self, v1: str, v2: str):
        """Property: Cannot need update in both directions."""
        update_1_to_2 = VersionComparator.needs_update(v1, v2)
        update_2_to_1 = VersionComparator.needs_update(v2, v1)
        assert not (update_1_to_2 and update_2_to_1)
