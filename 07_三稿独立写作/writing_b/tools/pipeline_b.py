"""Compatibility shim forwarding writing_b CLI calls to official default 07/v016."""
from __future__ import annotations

import sys
from pathlib import Path

V016_TOOLS = Path(__file__).resolve().parents[2] / "v016_第16版" / "tools"
if str(V016_TOOLS) not in sys.path:
    sys.path.insert(0, str(V016_TOOLS))

from pipeline_b import main  # noqa: E402

if __name__ == "__main__":
    main()
