"""Check currency source references against both CREATE numbering systems."""
from collections import Counter

from tools import stoneage_quest_currency_coverage as baseline
from tools.stoneage_quest_exchange_audit import (
    NPC, corrected_additional_create, frozen_catalogue, read, require,
)
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize


def _owners(source, catalogue, npc):
    paths = {s["path"] for s in source["source_scripts"]}
    files = {r[0]:r for r in npc["source_files"]}
    refs = {(r["create_source_path"], r["create_brace_ordinal"]):r
            for r in catalogue["source_creation_references"]}
    rows = {(r[0],r[1]):r for r in npc["create_rows"]}
    require(len(paths) == len(source["source_scripts"]) == 26
            and len(files) == len(npc["source_files"]) == 2205
            and len(rows) == len(npc["create_rows"]) == 4985
            and len(refs) == len(catalogue["source_creation_references"]) == 315, "duplicate source address")
    raw = {k for k,r in refs.items() if r["original_script_path"] in paths}
    indexed = {k for k,r in rows.items() if any(arg[0] in paths for arg in r[15])}
    result = []
    for src in source["source_scripts"]:
        path, sha = src["path"], src["source_sha256"]
        require(files[path][1:4] == [src["source_bytes"], sha, src["source_crc32"]], "different script")
        owners = []
        for owner in src["exact_create_refs"]:
            key = owner["create_path"], owner["block_ordinal"]
            require(key in indexed, "unreferenced or repeated CREATE")
            indexed.remove(key)
            row = rows[key]
            require(row[4:9] == [owner["block_sha256"], owner["floorid"], owner["graphic_literal"],
                                 owner["borncorner"], owner["borncenter"]]
                    and row[11] == owner["template_token"] == "changeevent"
                    and row[13] == owner["template_candidates"]
                    and row[15] == [[path, "EXACT_SAME_NPC_SUBTREE_PATH", sha]], "wrong indexed identity")
            file_sha = files[key[0]][2]
            old, corrected = corrected_additional_create(refs, key, row, file_sha, path, sha)
            require(old and (old["create_source_path"], old["create_brace_ordinal"]) in raw
                    and old["create_source_sha"] == file_sha and old["original_script_sha"] == sha
                    and old["original_script_path"] == path and old["floorid"] == row[5]
                    and old["graphic_alias_numeric"] == row[6] and old["borncenter_numeric"] == row[8],
                    "wrong archived reference")
            raw.remove((old["create_source_path"], old["create_brace_ordinal"]))
            owners.append(dict(create=key[0], indexed=key[1], brace=old["create_brace_ordinal"],
                               corrected=corrected, block=row[4], floor=row[5], graphic=row[6],
                               corner=row[7], center=row[8], archive=digest(old)))
        result.append(dict(script=path, sha256=sha, owners=owners, lines=[r["currency_line"] for r in src["branches"]]))
    require(not indexed and not raw, "unassigned CREATE reference")
    return result


def report():
    rows = _owners(_load(baseline.NAME, baseline.PIN), frozen_catalogue(), read(NPC))
    owners = [o for row in rows for o in row["owners"]]
    counts = Counter(r["sha256"] for r in rows)
    return dict(schema="stoneage.quest.currency-owners.r1", entries=rows, sha256=digest(rows),
                summary=dict(paths=len(rows), contents=len(counts), references=len(owners),
                             declarations=sum(len(r["lines"]) for r in rows),
                             corrected=sum(o["corrected"] for o in owners),
                             no_reference=[r["script"] for r in rows if not r["owners"]],
                             shared_content=[r["script"] for r in rows if counts[r["sha256"]] > 1]),
                limits=dict(runtime_spawn=False, reachability=False, player_write=False))


if __name__ == "__main__":
    result = report()
    print(serialize({k:result[k] for k in ("summary","sha256")}))
