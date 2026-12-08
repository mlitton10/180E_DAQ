"""Locations of the files that ship inside the daq180e package.

Everything is resolved relative to this file, so the program works no matter
which directory it is started from.
"""
from pathlib import Path

PACKAGE_DIR = Path(__file__).resolve().parent

DEFAULT_NETWORK_CONFIG = PACKAGE_DIR / "config" / "network_setup.json"
STYLESHEET = PACKAGE_DIR / "resources" / "styles" / "dark.qss"
MACHINE_CONFIG_DIR = PACKAGE_DIR / "data" / "machine_configurations"
MAGNET_DATA_DIR = PACKAGE_DIR / "data" / "magnet_information"
