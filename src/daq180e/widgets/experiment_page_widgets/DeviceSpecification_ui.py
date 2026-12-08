from pathlib import Path

from PyQt6.QtCore import pyqtSignal
from PyQt6.QtWidgets import QGridLayout
from daq180e.widgets.basic_templates.TextInputBox import DropdownRow
from daq180e.widgets.basic_templates.basic_application_widget import BasicAppWidget


class DeviceSpecification(BasicAppWidget):
    fileSelected = pyqtSignal(str)

    def __init__(self, file_paths: list[str], parent=None):
        super().__init__(parent)
        # Show short names ("180E_ICP_Configuration") in the menu, but hand out full paths.
        self._paths = {Path(p).stem: str(p) for p in file_paths}
        self.file_drop_down = DropdownRow("Select Device: ", list(self._paths), parent)
        self._initialize_widget()


    def _connect_signals(self):
        self.file_drop_down.optionSelected.connect(self._emit_file_selected)

    def _emit_file_selected(self, name: str):
        self.fileSelected.emit(self._paths[name])

    def _build_layout(self):
        main_layout = QGridLayout(self)

        self.file_drop_down.layout().setContentsMargins(0, 0, 0, 0)
        self.file_drop_down.layout().setSpacing(0)

        main_layout.addWidget(self.file_drop_down, 0, 1)

    def _initialize_widget(self):
        self._build_layout()
        self._connect_signals()

    def current_file(self) -> str:
        return self._paths[self.file_drop_down.current_option()]
