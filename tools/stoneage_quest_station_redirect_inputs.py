"""Recheck the ten redirects for which the actual target has a different standard input."""
import argparse
from pathlib import Path

from tools import stoneage_quest_request_minus_openings as openings
from tools import stoneage_quest_request_minus_redirects as redirects
from tools import stoneage_quest_station_ordinary_inputs as ordinary
from tools import stoneage_quest_station_transfer_inputs as transfer
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_probe import digest, sources, symbols
from tools.stoneage_quest_request_relay import serialize

PIN = "aee47cdd9e937939cd069bb9d7a25a1eca87425657267ebdcaee47850ca2c006"


def targets():
    original, data = ordinary.targets()
    stops, approved, prior = transfer.targets()
    require(digest(prior) == digest(data), "different opening archive")
    cases = list(openings._cases(openings._keys(approved), data["inputs"]))
    result, pins = {}, []
    for entry in redirects.report()["entries"]:
        i, j = entry["index"], entry["actual"]["index"]
        key, tag, actor, word = cases[i]
        other = cases[j][0]
        selected, _, scan, old = (original if j in original else stops)[j]
        before = openings._post(actor)
        same = entry["actual"]["same_input"]
        require(tag == "standard" and word == entry["keyword"] == selected["keyword"] is False
                and entry["status"] == "redirected" and key != other
                and key == (entry["script"],entry["ordinal"],entry["group"])
                and other == (key[0],*entry["selected"])
                and scan == data["scans"][i] == data["scans"][j]
                and entry["selected_section"] == selected["section"]
                and entry["before"] == before and same == (before == selected["before"])
                and (same or j in original), "redirect identity mismatch")
        pins.append([i,key,other,j,before,scan])
        result[i] = (entry, (dict(selected,before=before),actor,scan,old))
    require(len(result) == 16 and digest(pins) == PIN, "changed redirect set")
    return result, approved, data


def verify(root):
    cases, approved, data = targets()
    raw, scripts = sources(root, (p for p,_ in approved))
    inputs, _ = openings._read(scripts, approved)
    require(serialize(inputs) == serialize(data["inputs"]), "different conditions")
    flags = {v for _, now, end, _ in inputs for v in now+end} | {9,12,18,37,38,105,123,160,173,177,180}
    names = symbols(raw)
    records = []
    for i, (entry,target) in cases.items():
        if entry["actual"]["same_input"]:
            continue
        ref, actor, scan, _ = target

        def trial():
            probe = openings.OpeningProbe(raw,names)
            probe.allowed_flags = frozenset(flags)
            return [ordinary._trial(probe,scripts[ref["script"]],target,option,b"") for option in (4,8)]

        try:
            responses = trial()
            require(serialize(responses) == serialize(trial()), "different repeat")
        except ValueError:
            raise ValueError(f"unverified redirected input {i}") from None
        row = [i, ref["index"], digest([entry["section"],ref["section"],ref["before"],scan]), *responses]
        records.append(row)
        print("REDIRECT_REPLY "+serialize(row),flush=True)
    require(len(records)==10, "different comparison count")
    return dict(schema="stoneage.quest.redirect-inputs.r1", inputs=PIN, rows=len(records), repeat=2,
                sha256=digest(records), intended_selection=False, player_write=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    print("REDIRECT_SUMMARY " + serialize(verify(parser.parse_args().root)))
