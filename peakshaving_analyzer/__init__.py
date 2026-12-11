"""
PeakShavingAnalyzer package initialization.
"""

from importlib.metadata import PackageNotFoundError, version

from peakshaving_analyzer.config import Config
from peakshaving_analyzer.input import load_oeds_config, load_yaml_config
from peakshaving_analyzer.load_profile import LoadProfileAnalyzer, calculate_full_load_hours
from peakshaving_analyzer.output import Results
from peakshaving_analyzer.PSA import PeakShavingAnalyzer
from peakshaving_analyzer.util import create_default_yaml

__all__ = [
    "PeakShavingAnalyzer",
    "LoadProfileAnalyzer",
    "calculate_full_load_hours",
    "Config",
    "Results",
    "load_yaml_config",
    "load_oeds_config",
    "create_default_yaml",
]

# version is maintained in pyproject.toml only
try:
    __version__ = version("peakshaving-analyzer")
except PackageNotFoundError:  # package is not installed, e.g. when run from source
    __version__ = "unknown"
