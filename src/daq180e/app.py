"""Entry point: builds the main window with the ExperimentControl and Magnets tabs.

Start it with the `daq180e` command, `python -m daq180e`, or `python main.py`.
"""
import argparse
import sys
from pathlib import Path

from PyQt6.QtWidgets import QMainWindow, QTabWidget, QApplication, QStyleFactory

from daq180e.config import AppConfig
from daq180e.paths import DEFAULT_NETWORK_CONFIG, MACHINE_CONFIG_DIR, MAGNET_DATA_DIR, STYLESHEET
from daq180e.provenance import version_label
from daq180e.utils.file_util import list_data_files
from daq180e.widgets.MagnetControl import MagnetWidget, MagnetGeometry
from daq180e.widgets.experimentcontrol import ExperimentControl


class MainWindow(QMainWindow):
    def __init__(self, machine_config_paths, magnet_geometry_dir, config):
        super(MainWindow, self).__init__()

        self.config = config

        self.setWindowTitle(f"DAQ and Controls — daq180e {version_label()}")
        geometry = MagnetGeometry(magnet_geometry_dir)

        self.magnet_tab = MagnetWidget(geometry, magnet_ip=self.config.device_ip("magnet_control"))
        self.experiment_tab = ExperimentControl(machine_config_paths,
                                                device_ips=self.config)
        tabs = QTabWidget()
        tabs.addTab(self.experiment_tab, "ExperimentControl")
        tabs.addTab(self.magnet_tab, "Magnets")

        self.setCentralWidget(tabs)

    def closeEvent(self, event):
        self.experiment_tab.shutdown()
        self.magnet_tab.shutdown()
        super().closeEvent(event)


def parse_args(argv: list[str]) -> tuple[argparse.Namespace, list[str]]:
    parser = argparse.ArgumentParser(
        prog="daq180e",
        description="Data acquisition and experiment control for the 180E plasma device.",
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=DEFAULT_NETWORK_CONFIG,
        help="network_setup.json with the device IP addresses (default: %(default)s)",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {version_label()}")
    # Anything argparse doesn't recognise (e.g. -platform offscreen) is passed on to Qt.
    return parser.parse_known_args(argv)


def main(argv: list[str] | None = None) -> None:
    argv = sys.argv[1:] if argv is None else argv
    args, qt_args = parse_args(argv)

    app = QApplication([sys.argv[0], *qt_args])
    app.setStyle(QStyleFactory.create("Fusion"))
    app.setStyleSheet(STYLESHEET.read_text())

    config = AppConfig(args.config)

    machine_config_paths = list_data_files(MACHINE_CONFIG_DIR)
    window = MainWindow(machine_config_paths, MAGNET_DATA_DIR, config)

    window.show()

    sys.exit(app.exec())


if __name__ == '__main__':
    main()
