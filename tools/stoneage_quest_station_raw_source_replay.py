"""Run the same pinned local-only metadata checks for 45 pending station inputs."""
from tools import stoneage_quest_nonstation_raw_source_replay as raw


def targets():
    from tools.stoneage_quest_request_opening_outcomes import report

    rows = [row for row in report(status="opening_only")["entries"] if "site" in row]
    raw.require(len(rows) == 45 and not any(row["witnesses"] for row in rows),
                "station pending input scope changed")
    return [dict(row, section_expected=row["section"]) for row in rows]


def replay(npc_archive):
    return raw.replay_targets(npc_archive, targets(), "station")


if __name__ == "__main__":
    raw.main(replay)
