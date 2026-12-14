import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).parents[1]
SCRIPT = ROOT / "skills" / "termux-sshd" / "scripts" / "check-sshd.sh"


def run(tmp_path, pgrep_body, sshd=True):
    home = tmp_path / "home"
    (home / ".ssh").mkdir(parents=True, exist_ok=True)
    bindir = tmp_path / "bin"
    bindir.mkdir()
    pgrep = bindir / "pgrep"
    pgrep.write_text("#!/bin/sh\n" + pgrep_body + "\n")
    pgrep.chmod(0o755)
    if sshd:
        exe = bindir / "sshd"
        exe.write_text("#!/bin/sh\nexit 0\n")
        exe.chmod(0o755)
    env = dict(os.environ, HOME=str(home))
    env["PATH"] = "%s:%s" % (bindir, env.get("PATH", "/usr/bin:/bin"))
    proc = subprocess.run(["sh", str(SCRIPT)], cwd=str(tmp_path), env=env,
                          capture_output=True, text=True, timeout=60)
    facts = {}
    for line in proc.stdout.splitlines():
        key, sep, value = line.partition(": ")
        if sep:
            facts[key] = value
    return proc, facts


# On GNU/Linux pgrep compares the process name ("sshd"); on Termux it compares the
# full executable path, so `pgrep -x sshd` alone misses a running server there.
def test_finds_sshd_when_name_is_the_full_path(tmp_path):
    proc, facts = run(tmp_path, 'case "$*" in "-x sshd") exit 1 ;; esac\nexit 0')
    assert proc.returncode == 0, proc.stderr
    assert facts["sshd_running"] == "yes"


def test_finds_sshd_when_name_is_the_basename(tmp_path):
    proc, facts = run(tmp_path, 'case "$*" in "-x sshd") exit 0 ;; esac\nexit 1')
    assert proc.returncode == 0, proc.stderr
    assert facts["sshd_running"] == "yes"


def test_reports_not_running_when_no_process_matches(tmp_path):
    proc, facts = run(tmp_path, "exit 1")
    assert proc.returncode == 0, proc.stderr
    assert facts["sshd_running"] == "no"
