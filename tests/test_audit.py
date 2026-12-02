import subprocess
import sys
from pathlib import Path


def test_transparency_audit_passes():
    """No unexpected hosts, no eval/exec/pickle/etc. If this fails, review the new code before allowing it."""
    r = subprocess.run([sys.executable, str(Path(__file__).parent.parent / "scripts" / "audit.py")], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout
