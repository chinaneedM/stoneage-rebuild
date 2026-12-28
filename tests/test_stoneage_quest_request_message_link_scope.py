from pathlib import Path
import unittest

from tools import stoneage_quest_request_message_accept_links as accepts
from tools import stoneage_quest_request_message_reply_links as replies
from tools import stoneage_quest_request_message_special_links as special


def comparison_table(rows):
    yield "| 档案 | 下标 | 原目标 | 实选段与组 | 对照类别 | 独立记录位置 |"
    yield "| --- | ---: | --- | --- | --- | --- |"
    for r in rows:
        archive = "OPENINGS" if r["archive"] == "ordinary" else "ALTERNATES"
        label = {"reply": "消息回复", "silent": "无窗口", "request": "接取对照"}[r["result"]]
        positions = []
        for w in r["links"]:
            source = w["source"].split("REQUEST-")[-1].rsplit("-", 1)[0]
            positions.append(source+"."+ ".".join(map(str, w["position"][1:])))
        point = "、".join(positions)
        yield f'| {archive} | {r["index"]} | {r["target"]} | {r["selected"]} | {label} | {point} |'


class MessageLinkScope(unittest.TestCase):
    def test_interlock_reply_is_shared_but_request_is_separate(self):
        doc = replies.report()
        by_address = {replies._address(w): w for w in doc["witnesses"]}
        empty, end4, end42, both = special.report()["end_matrix"]
        w = empty["reply"]
        repeated = by_address[replies._address(w)]
        opening, = [r for r in doc["entries"] if r["archive"] == "ordinary" and r["index"] == 732]
        self.assertEqual(opening["links"], [repeated])
        for k in ("source", "blob", "position", "trace", "before", "script", "replies",
                  "changes", "headers", "post", "stop"):
            self.assertEqual(repeated[k], w[k])
        self.assertEqual(repeated["selected"], [w["selected"], None])
        self.assertNotIn(replies._address(end4["reply"]), by_address)
        self.assertEqual(end4["reply"]["changes"], [[1, [["take", 41]]]])
        self.assertIsNone(end42["reply"])
        self.assertIsNone(both["reply"])

    def test_redirected_accept_addresses_are_disjoint(self):
        a = {replies._address(w) for w in accepts.report()["entries"]}
        b = {replies._address(w) for w in replies.report()["entries"]}
        self.assertEqual(len(a | b), 47)
        self.assertFalse(a & b)

    def test_published_positions(self):
        path = Path(__file__).resolve().parents[1] / "docs/continuity/STONEAGE-QUEST-MESSAGE-LINKS-20261228.md"
        self.assertIn("\n".join(comparison_table(replies.report()["entries"])), path.read_text(encoding="utf-8"))
