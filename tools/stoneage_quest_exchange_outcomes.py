"""Read the public numerical window experiments without any original files.

The receipts retain digests of ordered rows, not individual callback traces.
Rebuild candidate rows for exactly the recorded bags and check each complete
array before returning anything. The older direct-call projection includes
143 delimiter controls. Their effects never enter the original window rows.
This is a fixed observation index, not a rule for evaluating other inventories.
"""
from collections import Counter
from dataclasses import dataclass
from hashlib import sha256
import json

from tools.stoneage_quest_exchange_audit import REC, ROOT, frozen_catalogue, git_blob, require
from tools.stoneage_quest_exchange_comparison import PATHS, _base
from tools.stoneage_quest_exchange_probe import digest


BOUNDARIES = ROOT / REC / "STONEAGE-QUEST-EXCHANGE-BOUNDARIES-20261225.json"
WINDOWS = ROOT / REC / "STONEAGE-QUEST-EXCHANGE-WINDOWS-20261225.json"
SHA256 = {
    BOUNDARIES: "2a71051554114b9b6b3ce0c15fd693c1fd1b74389ac6191a400a08c6148def10",
    WINDOWS: "d32471b8b85ec9d34a549ce7fe60725d28d8d2ab4a7e149fabc0e89eefcbf3b4",
}


@dataclass(frozen=True, slots=True)
class Outcome:
    """Slots are 5..19. An accepted call can still have a failed or partial grant."""
    ordinal: int
    branch: int
    kind: str
    cleared: tuple[int, ...] = ()
    requested: tuple[int, ...] = ()
    inserted: tuple[int, ...] = ()
    grant: int | None = None
    outer: int | None = None


def _read(path):
    raw = path.read_bytes()
    require(sha256(raw).hexdigest() == SHA256[path], "exchange receipt changed: " + path.name)
    return raw


def _bags(q, i):
    # The digest binds a row number, not its inventory IDs. Check the original
    # enumeration independently so that even a same-length reordering fails.
    if q == "17":
        for x in range(16):
            for y in range(16 - x):
                yield (2591,) * x + (2590,) * y
    else:
        for n in range(16):
            yield (2469 + i if q == "08" else 2446,) * n


def _direct_effect(ids, section):
    """Reconstruct the recorded first-free-slot stub, including its last failed request."""
    omitted = all(n is None for _, n in section["DelItem"])
    cleared = tuple(range(5, 5 + len(ids))) if omitted else ()
    (reward, quantity), = section["GetItem"]
    target = quantity or 1
    first = 5 + len(ids) - len(cleared)
    inserted = tuple(range(first, min(20, first + target)))
    failed = len(inserted) < target
    requested = (reward,) * (len(inserted) + int(failed))
    retired = [1000 + slot for slot in cleared]
    if failed:
        retired.append(2000 + len(requested))
    return [cleared, requested, inserted, retired, int(not failed), 1]


def _script(path, old, new, sections):
    q, i = old["group"], old["script_index"]
    kinds = {k: kind for k, kind, _ in new["section_counts"]}
    require(kinds.keys() == sections.keys() and set(kinds.values()) <= {"ack_only", "no_accept", "accepted"},
            "window section dispositions")
    result, prior_rows, original_rows = {}, [], []
    choices, kinds_seen = Counter(), Counter()
    for j, (ids, (state, branches)) in enumerate(zip(_bags(q, i), _base(q, i), strict=True)):
        require(ids == tuple(item.item_id for item in state.items), "initial inventory order")
        k = next((n for n, value in enumerate(branches) if value > 0), -1)
        prefix = branches if k == -1 else branches[:k + 1]
        branch = prefix[-1]
        choices[k, branch] += 1
        if k not in sections:
            boundary = "_rand" if k == -1 else "_getfdFromCharaIndex"
            prior_rows.append([k, prefix, boundary, None, None])
            continue
        projected = _direct_effect(ids, sections[k])
        prior_rows.append([k, prefix, "_NPC_MsgDisp", 6, projected])
        kind = kinds[k]
        kinds_seen[k, kind] += 1
        effect = projected if kind == "accepted" else None
        original_rows.append([j, k, branch, kind, effect])
        if effect is None:
            outcome = Outcome(k, branch, kind)
        else:
            cleared, requested, inserted, _, grant, outer = effect
            outcome = Outcome(k, branch, kind, cleared, requested, inserted, grant, outer)
        result[path, ids] = outcome

    require(digest(prior_rows) == old["effects_sha256"] == new["prior_projection_sha256"],
            "direct projection mismatch: " + path)
    require(digest(original_rows) == new["original_effects_sha256"],
            "original window effects mismatch: " + path)
    require([[*key, n] for key, n in sorted(choices.items())] == old["selected_branch_states"]
            and [[*key, n] for key, n in sorted(kinds_seen.items())] == new["section_counts"]
            and len(result) == len(original_rows) == new["counts"]["dialogues"]
            and len(prior_rows) - len(result) == new["counts"]["selector_only"], "window state coverage")
    return result


def load_outcomes() -> dict[tuple[str, tuple[int, ...]], Outcome]:
    """Return 429 original windows keyed by script and ordered initial template IDs.

    Each input occupies consecutive slots from 5. No gap, stack, alternative
    order, changed inventory or failure control is inferred from these keys.
    The 43 selector-only observations are verified and omitted.
    """
    old_raw = _read(BOUNDARIES)
    prior, windows = json.loads(old_raw), json.loads(_read(WINDOWS))
    require(windows["previous_blob"] == git_blob(old_raw)
            and windows["exe_sha256"] == prior["exe_sha256"], "different receipt origin")
    hashes = {s["path"]: s["original_sha256"] for s in frozen_catalogue()["source_scripts"]}
    files = {s["sha256"]: s for s in prior["inputs"]["files"] if s["focus"]}
    paths = [(q, i, path) for q, group in PATHS.items() for i, path in enumerate(group)]
    require(len(paths) == len(files) == len(prior["observations"]) == len(windows["observations"]) == 7,
            "exchange script count")
    outcomes = {}
    for (q, i, path), old, new in zip(paths, prior["observations"], windows["observations"], strict=True):
        require((q, i) == (old["group"], old["script_index"]) == (new["group"], new["script_index"])
                and hashes[path] == old["script_sha256"] and files[hashes[path]]["focus"] == q,
                "exchange script identity")
        sections = {s["ordinal"]: s for s in files[hashes[path]]["sections"]}
        outcomes.update(_script(path, old, new, sections))
    require(len(outcomes) == windows["base_counts"]["dialogues"] == 429
            and prior["base_counts"]["states"] - len(outcomes) == windows["base_counts"]["selector_only"] == 43,
            "exchange outcome coverage")
    return outcomes
