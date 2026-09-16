from __future__ import annotations

import sys
from pathlib import Path

# Conveniência para executar diretamente de um clone ainda não instalado.
root = Path(__file__).resolve().parents[1]
src = root / "src"
sys.path.insert(0, str(src))

from pinca_pecas.app import main  # noqa: E402


if __name__ == "__main__":
    raise SystemExit(main())
