"""Guard PET ownership; permit only separately accepted exact archive cleanup transitions."""
import argparse
import json
from pathlib import Path, PurePosixPath
import re
import subprocess

LOCK = "research/recovered/STONEAGE-REPOSITORY-DEPENDENCY-LOCK-R1.json"
GOVERNANCE = "chinaneedM/stoneage-rebuild"
PET = "chinaneedM/stoneage-pet"
CLEANUP = "research/recovered/STONEAGE-PC-ONLY-ARCHIVE-CLEANUP-AUTHORIZATION-R1.json"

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


# Frozen dependency repairs also require an exact, accepted BASE manifest.
# A path alone never authorizes a new transition.
EXACT_DEPENDENCY_REPINS = {
    "research/pets/PET-DETAIL-EVIDENCE03-CN2003-GM-ROLE-BRIDGE-R1.json": (
        "61669bd4f2fd64d5c33852ccc88e18d959a82ac0", "7fe9b7308f3e6fd6c5d457a6273b18e7d329c8af"),
    "research/pets/PET-ANNUAL-SUBORDINATE-NAMES-R1.json": (
        "7d669bb3bde0e3860a8f52b22dae0f0054a0a87a", "b621dada9e41fa87535ae5f11cea7c49f118a1db"),
    "research/pets/PET-FINAL-REVIEW-MATRIX-R1.json": (
        "8a3694119db2c0b83dbe6b0c54fc7d912a8493c6", "9dce4db89929d87b3b248289f07f0a6f54725577"),
    "tools/stoneage_pet_annual_names.py": (
        "daa588c186de27b58b7da19502ab8c1a2b322e57", "640e836d9ba233b3776edd738f3556d800b24bea"),
    "tools/stoneage_pet_final_review_matrix.py": (
        "1a2a309c72154ba7198dec8cff25864c49b167fe", "4ba6c953e1b973b0e3b2e35646fde8a2fc10a7c0"),
    "tools/stoneage_pet_high_first_64_coverage.py": (
        "bd820d02704666c2010dd85c970555524b14e109", "87abba59ba7448d7d7e1d713e9179f310df66a8c"),
    "tools/stoneage_pet_history_access.py": (
        "ce3b40234c6a09397228048bcd79a37cdcabae75", "2ead2e0c80ec1cc0580ca158257b854ca6db6490"),
    "tools/stoneage_pet_module_delivery_review.py": (
        "0b64fbbac6c933810489c7200dadb119d52eb3b1", "727a6670c91284c56971e7353408f382eb0ac498"),
}

def authorized_cleanup(manifest, blocked, blob_at):
    """An accepted base manifest cannot authorize arbitrary edits or future writes."""
    if manifest.get("schema") != "stoneage.pc-only-archive-cleanup-authorization.r1":
        raise ValueError("unknown archive cleanup schema")
    if any(manifest.get(k) is not False for k in
           ("allow_other_paths","allow_new_pet_records","allow_history_rewrite")):
        raise ValueError("unsafe archive cleanup authority")
    rows=manifest["allowed_changes"]
    by_path={r["path"]:r for r in rows}
    if len(by_path)!=len(rows):
        raise ValueError("duplicate archive cleanup path")
    for p,r in by_path.items():
        exact_repin = EXACT_DEPENDENCY_REPINS.get(p) == (r.get("before"), r.get("after"))
        if not (p.startswith("docs/continuity/STONEAGE-PET") or
                p.startswith("research/recovered/STONEAGE-PET") or exact_repin) or not owned(p):
            raise ValueError("unexpected archive cleanup path")
        if not all(isinstance(r[k],str) and re.fullmatch("[0-9a-f]{40}",r[k]) for k in ("before","after")) or r["before"]==r["after"]:
            raise ValueError("invalid archive cleanup identity")
    if set(blocked)!=set(by_path):
        return blocked
    if any((blob_at("base",p),blob_at("head",p))!=(r["before"],r["after"]) for p,r in by_path.items()):
        return blocked
    return []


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
    p="research/recovered/STONEAGE-PET91-TEST.json"
    manifest=dict(schema="stoneage.pc-only-archive-cleanup-authorization.r1",
                  allow_other_paths=False,allow_new_pet_records=False,allow_history_rewrite=False,
                  allowed_changes=[dict(path=p,before="a"*40,after="b"*40)])
    blobs=lambda side,path: ("a" if side=="base" else "b")*40
    assert authorized_cleanup(manifest,[p],blobs)==[]
    assert authorized_cleanup(manifest,[p,"research/pets/other.json"],blobs)
    assert authorized_cleanup(manifest,[p],lambda side,path:"c"*40)
    assert authorized_cleanup(manifest,[p],lambda side,path:"b"*40)
    for path, (old, new) in EXACT_DEPENDENCY_REPINS.items():
        assert decision(active, [path]) == [path]
        row = dict(path=path, before=old, after=new)
        scoped = dict(manifest, allowed_changes=[row])
        pair = lambda side, p: old if side == "base" else new
        assert authorized_cleanup(scoped, [path], pair) == []
        assert authorized_cleanup(scoped, [path], lambda side, p: new) == [path]
        assert authorized_cleanup(scoped, [path, "research/pets/other.json"], pair)
        for bad in (dict(row, path="research/pets/other.json"),
                    dict(row, before="0"*40), dict(row, after="0"*40)):
            try:
                authorized_cleanup(dict(scoped, allowed_changes=[bad]), [bad["path"]], pair)
            except ValueError as e:
                assert str(e) == "unexpected archive cleanup path"
            else:
                raise AssertionError("unauthorized dependency change accepted")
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
        # Read only the already accepted base manifest, never one proposed by the cleanup PR.
        try:
            raw=subprocess.check_output(["git","show",a.base+":"+CLEANUP],stderr=subprocess.DEVNULL)
        except subprocess.CalledProcessError:
            raw=None
        if raw is not None:
            manifest=json.loads(raw)
            def blob_at(side,path):
                return git("rev-parse",(a.base if side=="base" else a.head)+":"+path).decode().strip()
            blocked=authorized_cleanup(manifest,blocked,blob_at)
    if blocked:
        raise SystemExit("PET_AUTHORITY_BLOCKED: write in stoneage-pet, not archive:\n" + "\n".join(blocked))
    print("PET_AUTHORITY_GUARD_PASS; accepted base authority respected")
if __name__ == "__main__":
    main()
