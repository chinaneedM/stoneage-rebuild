"""Scan the curated reply-source corpus for exact identities of 23 pending inputs.

Five-field state equality is only a candidate. Direct identity additionally
requires script, ordinal, group, section, header and field 30 to match.
"""
from collections import Counter
import json

from tools import stoneage_quest_request_reply_sources as sources
from tools import stoneage_quest_request_reply_gaps as gaps
from tools import stoneage_quest_request_multiple_status as multiple
from tools.stoneage_character_npc_exchange_reference import frozen_catalogue
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_nonstation_source_branch_inventory import TARGETS, TARGETS_BLOB
from tools.stoneage_quest32_module_audit import ROOT, REC, git_blob
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize


def _targets():
    raw=(ROOT/REC/TARGETS).read_bytes()
    require(git_blob(raw)==TARGETS_BLOB,"pending target pin drift")
    doc=json.loads(raw)
    require(doc["target_count"]==23 and len(doc["targets"])==23,"target denominator changed")
    return doc["targets"]


def _reply_class(row):
    replies=row.get("replies") or []
    if not replies:
        return "none"
    if _same(replies,[4,1]) or _same(replies,[32,4,1]):
        return "accepted_sequence"
    if _same(replies,[8]):
        return "decline"
    return "other"


def report():
    targets=_targets()
    blocks={multiple._key(block):block for block in frozen_catalogue()["source_event_blocks"]}
    by_state={}
    for target in targets:
        by_state.setdefault(serialize(target["before"]),[]).append(target)

    samples=list(sources.observations())
    require(samples,"no curated reply-source observations")
    loaded,seen,manifest={},set(),{}
    matches=[]
    kinds=Counter()
    for path,module,position,before,field,row,label in samples:
        ref=gaps._locate(loaded,module,position,row)
        kinds[ref["kind"]]+=1
        source_key=serialize([ref["source"],position])
        require(source_key not in seen,"duplicate curated reply-source position")
        seen.add(source_key)
        pin=ref.get("blob") or ref.get("cases_sha256")
        require(pin,"reply source lacks a content pin")
        if ref["source"] in manifest:
            require(manifest[ref["source"]]==pin,"reply source pin changed")
        manifest[ref["source"]]=pin

        for target in by_state.get(serialize(before),[]):
            selected=row.get("selected") or []
            first=selected[0] if selected else None
            same_script=path==target["script"]
            same_ordinal=bool(first and len(first)==2 and first[0]==target["ordinal"])
            same_group=bool(first and len(first)==2 and first[1]==target["group"])
            header=gaps._header(row)
            same_header=_same(header,target["header"])
            block=blocks.get((path,target["ordinal"])) if same_script and same_ordinal else None
            source_section=block.get(multiple.SECTION) if block else None
            same_section=bool(block and _same(source_section,target["section"]))
            same_field30=_same(field,target.get("field30"))
            identity=all((same_script,same_ordinal,same_group,same_header,same_section,same_field30))
            reply_class=_reply_class(row)
            post=row.get("post")
            matches.append(dict(
                target_index=target["index"],
                target_number=target["number"],
                target_script=target["script"],
                source=ref["source"],
                source_kind=ref["kind"],
                source_blob=ref.get("blob"),
                source_cases_sha256=ref.get("cases_sha256"),
                source_position=list(position),
                source_script=path,
                source_label=label,
                source_trace_sha256=digest(row),
                source_state_sha256=digest(before),
                source_field30=field,
                source_selected=first,
                source_header=header,
                source_section=source_section,
                source_replies=row.get("replies") or [],
                source_stop=row.get("stop"),
                source_post_sha256=digest(post) if isinstance(post,list) else None,
                same_five_fields=True,
                same_field30=same_field30,
                same_script=same_script,
                same_ordinal=same_ordinal,
                same_group=same_group,
                same_header=same_header,
                same_section=same_section,
                exact_target_input_identity=identity,
                reply_class=reply_class,
                direct_input_response=identity and reply_class!="none",
                direct_accept_response=identity and reply_class=="accepted_sequence",
                direct_decline_response=identity and reply_class=="decline",
            ))

    matches.sort(key=lambda row:(row["target_index"],row["source"],serialize(row["source_position"])))
    by_target=Counter(row["target_index"] for row in matches)
    summary=dict(
        unresolved_targets=len(targets),
        curated_reply_source_positions=len(samples),
        unique_reply_source_positions=len(seen),
        source_kinds={key:kinds[key] for key in sorted(kinds)},
        source_files=len(manifest),
        five_field_match_links=len(matches),
        targets_with_five_field_matches=len(by_target),
        cross_script_state_matches=sum(not row["same_script"] for row in matches),
        same_script_matches=sum(row["same_script"] for row in matches),
        same_section_matches=sum(row["same_section"] for row in matches),
        exact_target_input_identities=sum(row["exact_target_input_identity"] for row in matches),
        direct_input_responses=sum(row["direct_input_response"] for row in matches),
        direct_accept_responses=sum(row["direct_accept_response"] for row in matches),
        direct_decline_responses=sum(row["direct_decline_response"] for row in matches),
        field30_mismatches=sum(not row["same_field30"] for row in matches),
    )
    document=dict(
        schema="stoneage.quest.nonstation.exact-reply-matches.r1",
        sources=dict(
            pending_targets_blob=TARGETS_BLOB,
            reply_source_manifest=manifest,
            reply_source_manifest_sha256=digest(manifest),
        ),
        summary=summary,
        targets=targets,
        matches=matches,
        limits=dict(
            source_scope="curated reply_sources.observations() only",
            source_positions_are_unique=True,
            five_field_state_match_is_not_direct_reply=True,
            direct_identity_requires_script_ordinal_group_section_header_field30=True,
            cross_script_state_match_is_not_direct_reply=True,
            independent_trial_is_not_continuous_player_session=True,
            service_stop_is_not_successful_response=True,
            direct_accept_response_created=False,
            service_return_inferred=False,
            player_write=False,
            gameplay_enabled=False,
        ),
    )
    document["sha256"]=digest(document)
    return document


def verify(document=None):
    actual=report()
    if document is not None:
        require(serialize(actual)==serialize(document),"non-station exact reply report drift")
    require(actual["sha256"]==digest({key:value for key,value in actual.items() if key!="sha256"}),
            "non-station exact reply digest mismatch")
    return actual


if __name__=="__main__":
    print(json.dumps(verify(),ensure_ascii=False,sort_keys=True,indent=2))
