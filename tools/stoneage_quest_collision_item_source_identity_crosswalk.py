"""Cross-check original item-row identities behind QUEST13/QUEST26 exchange candidates.

Image aliases and preview PNGs are not item identities. This report binds the
candidate item numbers to source itemset rows while preserving that distinction.
"""
import json
from pathlib import Path

from tools.stoneage_quest_exchange_audit import git_blob, require
from tools.stoneage_quest_request_probe import digest

ROOT = Path(__file__).resolve().parents[1] / "research" / "recovered"
Q13 = ("STONEAGE-QUEST13-GOA-ULI-LETTERS-ORIGINAL-SOURCE-R1.json",
       "660a9fb36e0ee5bb83d57e191c797c689b77314b")
Q26 = ("STONEAGE-QUEST26-SHELL-FLOWER-FLAG2-SOURCE-R1.json",
       "c106547ab9228c9505d84f69d8198743a6c2c17c")


def _read(spec):
    name, expected = spec
    raw = (ROOT / name).read_bytes()
    require(git_blob(raw) == expected, name + " report blob changed")
    return json.loads(raw)


def _q13_items(doc):
    rows = {}
    for item in doc["item_source_evidence"]:
        item_id = item["item_id"]
        original = next(row for row in item["original_rows"]
                        if row["source_table"] == "itemset.txt")
        rows[item_id] = dict(
            item_id=item_id,
            source_row=original["source_row_1based"],
            source_row_sha256=original["original_line_without_newline_sha256"],
            image_alias=item["original_image_alias"],
            candidate_png_sha256=item["candidate_PNG_sha256"],
        )
    return rows


def _q26_items(doc):
    rows = {}
    for item in doc["source_items"]:
        item_id = item["item_ID"]
        original = next(row for row in item["source_rows"] if row["table"] == "itemset.txt")
        rows[item_id] = dict(
            item_id=item_id,
            source_row=original["row"],
            source_row_sha256=original["sha256"],
            image_alias=original["image_alias"],
            candidate_png_sha256=item["candidate_PNG_sha256"],
        )
    return rows


def report():
    q13 = _q13_items(_read(Q13))
    q26 = _q26_items(_read(Q26))
    require(2414 in q13 and 2424 in q13 and 2425 in q13 and 2426 in q13
            and 2414 in q26 and 2415 in q26, "collision item population changed")

    exact_2414 = dict(
        q26_item=q26[2414], q13_item=q13[2414],
        exact_original_itemset_row_identity=(
            q26[2414]["source_row_sha256"] == q13[2414]["source_row_sha256"]
        ),
        exact_image_alias_identity=q26[2414]["image_alias"] == q13[2414]["image_alias"],
        exact_preview_png_identity=q26[2414]["candidate_png_sha256"] == q13[2414]["candidate_png_sha256"],
    )
    require(all(exact_2414[key] for key in (
        "exact_original_itemset_row_identity", "exact_image_alias_identity",
        "exact_preview_png_identity",
    )), "QUEST13/QUEST26 item 2414 source row identity differs")

    alias_pairs = [
        dict(left=q26[2415], right=q13[2424],
             same_image_alias=q26[2415]["image_alias"] == q13[2424]["image_alias"],
             same_preview_png=q26[2415]["candidate_png_sha256"] == q13[2424]["candidate_png_sha256"],
             same_original_itemset_row=q26[2415]["source_row_sha256"] == q13[2424]["source_row_sha256"]),
        dict(left=q13[2425], right=q13[2426],
             same_image_alias=q13[2425]["image_alias"] == q13[2426]["image_alias"],
             same_preview_png=q13[2425]["candidate_png_sha256"] == q13[2426]["candidate_png_sha256"],
             same_original_itemset_row=q13[2425]["source_row_sha256"] == q13[2426]["source_row_sha256"]),
    ]
    require(all(row["same_image_alias"] and row["same_preview_png"]
                and not row["same_original_itemset_row"] for row in alias_pairs),
            "image alias/source row distinction changed")

    document = dict(
        schema="stoneage.quest.collision-item-source-identity-crosswalk.r1",
        q13_report=dict(path=Q13[0], blob=Q13[1]),
        q26_report=dict(path=Q26[0], blob=Q26[1]),
        exact_cross_report_identity=exact_2414,
        shared_image_alias_nonidentity_pairs=alias_pairs,
        limits=dict(
            image_alias_is_item_identity=False,
            preview_png_is_item_identity=False,
            shared_source_row_is_official_deployment_identity=False,
            item_metadata_proves_request_accept_pairing=False,
            item_metadata_proves_transfer=False,
        ),
    )
    document["sha256"] = digest(document)
    return document


if __name__ == "__main__":
    print(json.dumps(report(), ensure_ascii=False, sort_keys=True, indent=2))
