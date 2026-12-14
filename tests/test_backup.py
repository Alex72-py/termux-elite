import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).parents[1]
SCRIPT = ROOT / "skills" / "termux-backup" / "scripts" / "estimate-backup-size.sh"


def run(tmp_path, shim=None, env=None):
    home = tmp_path / "home"
    home.mkdir(exist_ok=True)
    full = dict(os.environ, HOME=str(home))
    if shim:
        bindir = tmp_path / "shim"
        bindir.mkdir(exist_ok=True)
        for name, body in shim.items():
            f = bindir / name
            f.write_text("#!/bin/sh\n" + body + "\n")
            f.chmod(0o755)
        full["PATH"] = "%s:%s" % (bindir, full.get("PATH", "/usr/bin:/bin"))
    full.update(env or {})
    return subprocess.run(["sh", str(SCRIPT)], cwd=str(tmp_path), env=full,
                          capture_output=True, text=True, timeout=60)


def test_slow_walk_is_bounded_and_reported(tmp_path):
    # A cold cache over a large home can outlast the caller's timeout; the helper
    # must return facts instead of being killed with no output.
    r = run(tmp_path, shim={"du": "sleep 5; echo 123\t/"}, env={"TERMUX_ELITE_DU_TIMEOUT": "1"})
    assert r.returncode == 0, r.stderr
    assert "home_kib: unknown" in r.stdout
    assert "scan_note:" in r.stdout


def test_free_space_is_kib_not_512_byte_blocks(tmp_path):
    # Toybox reports 512-byte blocks for `df -P`; only `-k` guarantees KiB.
    df = "\n".join([
        'case "$1" in',
        '  *k*) blocks="1024-blocks"; avail=2097152 ;;',
        '  *) blocks="512-blocks"; avail=4194304 ;;',
        'esac',
        'echo "Filesystem $blocks Used Available Capacity Mounted on"',
        'echo "/dev/block/dm-54 $avail 0 $avail 1% /data/user/0"',
    ])
    r = run(tmp_path, shim={"df": df, "du": 'echo "1000\t/"'})
    assert r.returncode == 0, r.stderr
    assert "target_free_mib: 2048" in r.stdout
