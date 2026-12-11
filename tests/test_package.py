from importlib.metadata import version

import peakshaving_analyzer


def test_all_names_are_exported():
    for name in peakshaving_analyzer.__all__:
        assert hasattr(peakshaving_analyzer, name), name


def test_star_import():
    namespace = {}
    exec("from peakshaving_analyzer import *", namespace)

    assert "LoadProfileAnalyzer" in namespace


def test_version_matches_package_metadata():
    assert peakshaving_analyzer.__version__ == version("peakshaving-analyzer")
