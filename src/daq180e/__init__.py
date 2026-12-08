"""Data acquisition and experiment control for the 180E plasma device."""
from importlib.metadata import PackageNotFoundError, version

try:
    # Set by setuptools-scm from the latest git tag when the package is pip-installed.
    __version__ = version("daq180e")
except PackageNotFoundError:  # running from a source tree that was never installed
    __version__ = "0+unknown"
