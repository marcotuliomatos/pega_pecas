from __future__ import annotations

import sys

from . import __version__
from .platform_utils import configure_native_qt_plugin_path


def main() -> int:
    # O PyInstaller configura primeiro os plugins Qt empacotados. No Linux,
    # acrescentamos os plugins Qt6 do sistema antes de importar/criar a GUI,
    # permitindo que o Qt encontre estilos nativos como Breeze quando compatíveis.
    configure_native_qt_plugin_path()

    from PySide6.QtWidgets import QApplication

    from .main_window import MainWindow

    app = QApplication(sys.argv)
    app.setApplicationName("Pega Peças")
    app.setApplicationVersion(__version__)
    app.setOrganizationName("Hudson Queiroz")
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
