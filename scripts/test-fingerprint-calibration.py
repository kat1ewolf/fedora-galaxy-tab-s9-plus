#!/usr/bin/python3
# SPDX-License-Identifier: MIT
"""gts9p-fingerprint-calibration against temporary directories (as any user)."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

HELPER = Path(__file__).resolve().parents[1] / "packaging/gts9p/usr/libexec/gts9p-fingerprint-calibration"


def run(env, *args):
    p = subprocess.run([sys.executable, str(HELPER), *args], env=env,
                       capture_output=True, text=True)
    return p.returncode, (json.loads(p.stdout) if p.stdout.strip() else None), p.stderr


with tempfile.TemporaryDirectory() as d:
    d = Path(d)
    own, state, generic = d / "own", d / "state", d / "generic"
    (state / "firmware").mkdir(parents=True)
    generic.mkdir()
    (generic / "egoptbds.dat").write_bytes(b"generic")
    (state / "firmware" / "egoptbds.dat").write_bytes(b"generic")
    (state / "provenance.json").write_text(json.dumps({"sources": {"egoptbds.dat": {
        "from": "package:/x/egoptbds.dat"}}, "warnings": ["egoptbds.dat taken from the packaged firmware, not from this unit"]}))
    env = dict(os.environ, GTS9P_FP_CAL_DIR=str(own), GTS9P_FP_STATE=str(state),
               GTS9P_FP_GENERIC=str(generic), PATH="/nonexistent")   # no restorecon/systemctl
    code, status, err = run(env, "import-inbox")
    assert code == 0 and status["generic"] and status["source"] == "generic", (code, status, err)
    # A wrong name is refused.
    bad = d / "other.dat"
    bad.write_bytes(b"x")
    code, _s, err = run(env, "import", str(bad))
    assert code == 1 and "named egoptbds.dat" in err, err
    # The owner's file.
    pick = d / "pick" / "egoptbds.dat"
    pick.parent.mkdir()
    pick.write_bytes(b"mine")
    code, status, err = run(env, "import", str(pick))
    assert code == 0 and not status["generic"] and status["source"] == "file", (status, err)
    assert (state / "firmware" / "egoptbds.dat").read_bytes() == b"mine"
    prov = json.loads((state / "provenance.json").read_text())
    assert prov["sources"]["egoptbds.dat"]["from"] == "override:file" and not prov["warnings"], prov
    # Android's, through the inbox.
    (own / "inbox").mkdir()
    (own / "inbox" / "egoptbds.dat").write_bytes(b"android")
    code, status, err = run(env, "import-inbox")
    assert code == 0 and status["source"] == "android" and not (own / "inbox").exists(), (status, err)
    assert (own / "egoptbds.dat").read_bytes() == b"android"
    # Back to the generic one.
    code, status, err = run(env, "reset")
    assert code == 0 and status["generic"] and not (own / "egoptbds.dat").exists(), (status, err)
    assert (state / "firmware" / "egoptbds.dat").read_bytes() == b"generic"
    # The published status is world-readable.
    assert oct((own / "status.json").stat().st_mode & 0o777) == "0o644"
print("test-fingerprint-calibration: ok")
