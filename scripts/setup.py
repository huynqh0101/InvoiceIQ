"""Check project skills offline and recover missing tracked files from HEAD."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / ".agents" / "skills"


def digest(folder):
    result = hashlib.sha256()
    for file in sorted(folder.rglob("*"), key=lambda p: p.as_posix()):
        if file.is_file():
            result.update(file.relative_to(folder).as_posix().encode() + b"\0")
            result.update(hashlib.sha256(file.read_bytes().replace(b"\r\n", b"\n")).digest())
    return result.hexdigest()


def recover():
    def git(*args):
        return subprocess.check_output(["git", "-C", str(ROOT), *args], stderr=subprocess.PIPE)

    try:
        files = git("ls-tree", "-rz", "--name-only", "HEAD", "--", ".agents/skills", ".agents/skills.lock.json")
    except (OSError, subprocess.CalledProcessError):
        return
    for raw in files.split(b"\0"):
        if not raw:
            continue
        path = Path(raw.decode())
        target = ROOT / path
        if target.exists() or ROOT not in target.resolve().parents:
            continue
        data = git("show", "HEAD:./" + path.as_posix())
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as out:
            out.write(data)
        print("Restored", path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Check without restoring files")
    if not parser.parse_args().check:
        recover()
    lock = json.loads((ROOT / ".agents/skills.lock.json").read_text(encoding="utf-8"))
    expected = {"architecture-design", "fastapi", "supabase-postgres-best-practices", "security-threat-model"}
    if set(lock) != expected:
        raise ValueError("Unexpected skills in lock file")
    failed = False
    for name in [*lock, "invoiceiq-domain", "invoiceiq-learning"]:
        folder = SKILLS / name
        spec = folder / "SKILL.md"
        ok = spec.is_file() and "name: " + name in spec.read_text(encoding="utf-8").replace('"', '').splitlines()
        if name in lock:
            ok = ok and digest(folder) == lock[name]["sha256"]
        print("OK" if ok else "Missing or modified:", name)
        failed |= not ok
    return int(failed)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as error:
        sys.exit(str(error))
