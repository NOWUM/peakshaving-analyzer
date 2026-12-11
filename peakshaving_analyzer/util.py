import shutil
from importlib import resources
from pathlib import Path


def create_default_yaml(path: str | Path = "config.yaml") -> Path:
    """Write the documented example configuration (config.example.yml) to the given path.

    Args:
        path (str | Path): Where to write the configuration file. Defaults to "config.yaml".

    Returns:
        Path: The path of the written configuration file.
    """
    path = Path(path)
    example = resources.files("peakshaving_analyzer").joinpath("config.example.yml")
    with resources.as_file(example) as example_path:
        shutil.copyfile(example_path, path)

    return path
