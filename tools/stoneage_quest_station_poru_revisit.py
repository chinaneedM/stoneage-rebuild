"""Keep one supplied actor across confirmation, a failed grant and two visits.

No player state or private text is loaded. The tests use the same isolated
fault controls and material fixture as the archived Poru observations.
"""
import argparse
from dataclasses import replace
from pathlib import Path

from tools import stoneage_quest_request_poru as poru
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_probe import compact, digest, sources, symbols, talk
from tools.stoneage_quest_request_relay import serialize


def observe(probe, script, mode):
    require(mode in (None, "factory", "insert"), "unsupported grant control")
    # This is the only start in a trial. All later contacts receive both
    # return values and the same probe, even after a failed grant.
    bag, work = probe.start(replace(poru.INITIAL[65], ids=poru.MATERIALS[65]))
    request, bag, work = talk(probe, script, bag, work, decline=True)
    delivery, bag, work = talk(probe, script, bag, work, decline=mode is None, fault=mode)
    if mode is None:
        first, bag, work = talk(probe, script, bag, work)
        first = compact(first)
    else:
        first, bag, work = poru._opening(probe, script, bag, work)
    again, bag, work = talk(probe, script, bag, work)
    return [compact(request), compact(delivery), first, compact(again)]


def check(rows, mode, original):
    expected = [original["preloaded"], original["independent"] if mode is None else original["controls"][mode],
                original["repeat"] if mode is None else original["controls"]["refill"], original["repeat"]]
    for pos, (actual, prior) in enumerate(zip(rows, expected, strict=True)):
        require(serialize(actual) == serialize(prior), f"changed contact {pos} in {mode}")
    return dict(mode=mode or "normal", contacts=[digest(r) for r in rows],
                selections=[r["selected"][0] for r in rows],
                grants=[r["inserted"] for r in rows], cleared=[r["cleared"] for r in rows],
                states=[digest(r["post"]) for r in rows])


def verify(root):
    original = poru.load_report()["observations"]["65"]
    require(poru.ASK[65] == poru.GIVE[65], "unverified contact")
    raw, scripts = sources(root, [poru.ASK[65]])
    names = symbols(raw)
    result = []
    for mode in (None, "factory", "insert"):
        repeats = []
        for _ in range(2):
            rows = observe(poru.PoruProbe(raw, names), scripts[poru.ASK[65]], mode)
            repeats.append(check(rows, mode, original))
        require(repeats[0] == repeats[1], "unstable Poru revisit")
        result.append(repeats[0])
    return dict(schema="stoneage.quest.poru-revisit.r1", source=poru.BLOB,
                entries=result, repeat=2, sha256=digest(result),
                limits=dict(native_inventory=False, original_save=False, natural_materials=False,
                            observed_location=False, service_run=False, enabled=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    print("PORU_REVISIT " + serialize(verify(parser.parse_args().root)))
