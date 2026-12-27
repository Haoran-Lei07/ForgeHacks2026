"""ForgeHacks backend v1."""
# Both Python entry points are normally launched from their own subdirectory.
from pathlib import Path
import sys

_root = str(Path(__file__).resolve().parents[2])
if _root not in sys.path:
    sys.path.append(_root)
