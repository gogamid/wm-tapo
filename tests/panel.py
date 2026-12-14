"""Run WM's interpreter against the shipped panel with a local, simulated bulb.

Run: python tests/panel.py [path/to/wmpy]
"""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

root = Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as folder:
    panel = Path(folder) / "panel"
    shutil.copytree(root / "tapo-local", panel)
    shutil.copyfile(root / "tests/fake_lamp.py", panel / "klap.py")
    shutil.copyfile(root / "tests/controls.py", panel / "test.py")
    cli = sys.argv[1] if len(sys.argv) > 1 else "wmpy"
    sys.exit(subprocess.run([cli, "test", str(panel)]).returncode)
