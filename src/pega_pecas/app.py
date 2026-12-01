from __future__ import annotations

import sys

from . import __version__
from .platform_utils import configure_native_qt_plugin_path


def main() -> int:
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
