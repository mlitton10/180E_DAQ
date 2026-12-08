import os
import sys
from pathlib import Path

from PyQt6.QtWidgets import QMainWindow, QTabWidget, QApplication, QStyleFactory

from src.config import AppConfig
from src.utils.file_util import list_data_files
from src.widgets.MagnetControl import MagnetWidget, MagnetGeometry
from src.widgets.experimentcontrol import ExperimentControl


class MainWindow(QMainWindow):
	def __init__(self, machine_config_paths, magnet_geometry_dir, config):
		super(MainWindow, self).__init__()

		self.config = config

		self.setWindowTitle("DAQ and Controls")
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

def main():
	style_path = os.path.join(
		"src/resources",
		"styles",
		"dark.qss"
	)

	config_path = Path("src/config", "network_setup.json")

	app = QApplication(sys.argv)
	app.setStyle(QStyleFactory.create("Fusion"))

	with open(style_path) as f:
		app.setStyleSheet(f.read())

	config = AppConfig("src/config/network_setup.json")

	machine_configuration_dir = "src/data/machine_configurations/"
	magnet_geometry_dir = "src/data/magnet_information/"
	machine_config_paths = list_data_files(machine_configuration_dir)
	window = MainWindow(machine_config_paths, magnet_geometry_dir, config)

	window.show()

	sys.exit(app.exec())


if __name__ == '__main__':

	main()
