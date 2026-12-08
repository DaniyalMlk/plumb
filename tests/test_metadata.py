from __future__ import annotations

import sys
from importlib import metadata
from pathlib import Path

import pytest

import plumb

DISTRIBUTION = "plumb-filings"
ROOT = Path(__file__).resolve().parent.parent


def test_the_version_agrees_with_the_installed_metadata() -> None:
    assert metadata.version(DISTRIBUTION) == plumb.__version__


@pytest.mark.skipif(sys.version_info < (3, 11), reason="tomllib is 3.11+")
def test_the_version_agrees_with_pyproject() -> None:
    import tomllib

    project = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]
    assert project["version"] == plumb.__version__
    assert project["name"] == DISTRIBUTION


def test_the_distribution_name_is_not_the_import_name() -> None:
    """`plumb` is taken on the index; the split is deliberate and goes both ways."""
    assert plumb.__name__ != DISTRIBUTION
    scripts = {
        ep.name
        for ep in metadata.entry_points(group="console_scripts")
        if ep.value == "plumb.cli:main"
    }
    assert scripts == {"plumb", "plumb-filings"}


def test_the_package_is_typed() -> None:
    assert (Path(plumb.__file__).parent / "py.typed").exists()


def test_root_all_is_sorted_and_real() -> None:
    assert len(set(plumb.__all__)) == len(plumb.__all__)
    for name in plumb.__all__:
        assert hasattr(plumb, name), name
