"""Guard the PET ownership boundary; no source deletion, no automatic authority switch."""
import argparse
import json
from pathlib import Path, PurePosixPath
import re
import subprocess

LOCK = "research/recovered/STONEAGE-REPOSITORY-DEPENDENCY-LOCK-R1.json"
GOVERNANCE = "chinaneedM/stoneage-rebuild"
PET = "chinaneedM/stoneage-pet"

# Shared tools and cross-module governance remain writable in the main repo.
# Historical PET-named files are frozen only after an explicit authority switch.
PREFIXES = ("research/pets/", "docs/pets/", "docs/continuity/STONEAGE-PET",
            "tools/stoneage_pet_", "tests/test_stoneage_pet_", ".github/workflows/pet")
def owned(path):
    p = PurePosixPath(path)
    if p.is_absolute() or ".." in p.parts:
        raise ValueError("unsafe changed path")
    if path == "tools/stoneage_pet_write_authority_guard.py":
        return False
    if path.startswith(PREFIXES):
        return True
    if path.startswith("research/recovered/") and re.match(r"STONEAGE-PET(?:[0-9]|-|\.)", p.name):
        return True
    return False

def decision(lock, paths):
    transition = lock.get("pet", {}).get("authority_transition")
    if not transition:
        return []
    state = transition["state"]
    writer = transition["current_writer"]
    if state == "PREPARED_NOT_ACTIVE" and writer == GOVERNANCE:
        return []
    if state == "ACTIVE" and writer == PET:
        return sorted(set(p for p in paths if owned(p)))
    if state == "ROLLBACK" and writer == GOVERNANCE:
        return []
    raise ValueError("inconsistent PET authority state")

def selftest():
    prepared = {"pet": {"authority_transition": {"state": "PREPARED_NOT_ACTIVE", "current_writer": GOVERNANCE}}}
    active = {"pet": {"authority_transition": {"state": "ACTIVE", "current_writer": PET}}}
    rollback = {"pet": {"authority_transition": {"state": "ROLLBACK", "current_writer": GOVERNANCE}}}
    paths = ["research/pets/pet.json", "docs/pets/guide.md",
             "docs/continuity/STONEAGE-PET124-evidence.md", "tools/stoneage_pet_gap_queue.py",
             "tests/test_stoneage_pet_atlas.py", ".github/workflows/pet-annual-names.yml",
             "research/recovered/STONEAGE-PET126T-COVERAGE.json",
             "docs/PROJECT-CONTINUITY-PROTOCOL-R1.md", LOCK,
             "tools/stoneage_pet_write_authority_guard.py", "tools/stoneage_rd_codec.py",
             "research/recovered/STONEAGE-STORAGE-INVENTORY-R1.json", "research/npc/new.json"]
    assert not decision(prepared, paths)
    assert decision(active, paths) == sorted(paths[:7])
    assert not decision(rollback, paths)
    assert not decision({}, paths)
    try:
        decision({"pet": {"authority_transition": {"state": "ACTIVE", "current_writer": GOVERNANCE}}}, [])
    except ValueError:
        pass
    else:
        raise AssertionError("inconsistent authority accepted")
    assert owned("research/recovered/STONEAGE-PET27-QUEUE.json")
    assert not owned("research/recovered/STONEAGE-PETITION-OTHER.json")
    print("PET_AUTHORITY_GUARD_SELFTEST_PASS prepared/active/rollback; shared and governance allowed")

def git(*args):
    return subprocess.check_output(["git", *args])
def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--base")
    ap.add_argument("--head")
    a = ap.parse_args()
    if a.selftest:
        selftest()
        return
    if not a.base or not a.head:
        ap.error("--base and --head required")
    # Read the accepted BASE lock, not the proposed lock: a PR cannot bypass
    # the freeze by changing its own state. Separate governance-only switch PR.
    lock = json.loads(git("show", a.base + ":" + LOCK))
    changed = git("diff", "--no-renames", "--name-only", "-z", a.base, a.head).decode("utf-8").split("\0")
    blocked = decision(lock, [p for p in changed if p])
    if blocked:
        raise SystemExit("PET_AUTHORITY_BLOCKED: write in stoneage-pet, not archive:\n" + "\n".join(blocked))
    print("PET_AUTHORITY_GUARD_PASS; accepted base authority respected")
if __name__ == "__main__":
    main()
