"""Event 44. Same-floor approaches only, with no acceptance of a pet reward."""
from functools import cache
import json

from tools import stoneage_quest_request_garuna_lab as travel
from tools import stoneage_quest_request_quiz as quiz
from tools import stoneage_quest_request_quiz_walk as walk
from tools import stoneage_quest_request_ruri_lab as guard
from tools.stoneage_quest_exchange_audit import require

seq = travel.seq
PROFILES = {f"{f}-{n}": (f, a, b, n) for f, a, b in quiz.KEYS for n in (0,14)}


def _move(rows, a, b):
    row, = [r for r in rows if (r["from_site"], r["to_site"]) == (a,b)]
    origin, target = walk.STANDS[a], walk.STANDS[b]
    require((a,b) in walk.PAIRS or (b,a) in walk.PAIRS, "cross-floor pairing")
    require(row["complete"] is True and row["placements"] == [] and row["steps"] == 1
            and origin[0][0] == target[0][0] and (tuple(row["start"]),row["facing_start"]) == origin
            and (tuple(row["stand"]),row["facing"]) == target, "wrong same-floor walk")
    return travel._Move(travel._Place(b, *target, row["walk_sha256"]), (), 1)


@cache
def _all():
    evidence, paths = quiz.load_report(), walk.source_scope()
    result = {}
    for name, (floor, a, b, n) in PROFILES.items():
        request, decline, repeat = evidence["observations"]["trials"][str(n)]
        for key in (a,b):
            row, = [p for p in evidence["points"] if p[1] == key]
            (f,x,y), face = walk.STANDS[key]
            require(f == floor and row[:4] == [floor,key,x,y-1] and face == 0, "mismatched owner")
        initial = quiz.Start((2479,)*n)
        after = quiz.Start((*initial.ids,2753), (44,))
        require(request["post"] == decline["post"] == repeat["post"] == quiz._post(after)
                and decline == repeat and decline["replies"] == [8], "unexpected final state")
        leg = seq._Leg(quiz.ASK, 44, 3, initial, after, tuple(enumerate(initial.ids,5)),
                       tuple(map(tuple, request["post"][0])),tuple(map(tuple, request["headers"])),
                       tuple(request["replies"]), request["changes"][0][0]-1)
        result[name] = (travel._Place(a, *walk.STANDS[a]), initial,
                        (leg, _move(paths["routes"],a,b), _move(paths["routes"],b,a)))
    return result


class _Trial(guard._Trial):
    family = "quiz"
    names = tuple(PROFILES)
    paths = {1: quiz.ASK, 2: quiz.GIVE, 4: quiz.ASK, 5: quiz.GIVE}

    @staticmethod
    def plan(name):
        return _all()[name]

    def decline(self, owner, button):
        # No affirmative action exists here. A refusal does not add a step
        # to an otherwise identical saved image.
        _, _, b, _ = PROFILES[self.name]
        if (type(owner) is not int or owner != b or type(button) is not int or button != 8
                or self.index != 2 or not self.clean()):
            return False
        return self.snapshot.session.player_position == travel.MapPosition(*walk.STANDS[b][0])


def _run(name):
    floor, a, b, n = PROFILES[name]
    with _Trial(name) as trial:
        guard._finish_window(trial)
        require(trial.travel(*trial.next.ticket), "missed receiver")
        trial.reload()
        offered = trial.store.load(travel.SLOT)
        for _ in range(2):
            require(not trial.decline(b,4) and trial.decline(b,8)
                    and trial.store.load(travel.SLOT) == offered, "invalid receiver state")
            trial.reload()
        require(trial.travel(*trial.next.ticket), "return")
        trial.reload()
        key = seq._slot(5+n)
        player = trial.snapshot.session.player_state
        require(trial.clean() and trial.next is None and player.inventory[key].template_id.value == 2753
                and trial.snapshot.session.player_position == travel.MapPosition(*walk.STANDS[a][0])
                and trial.open(quiz.GIVE) == "held", "missing item or foreign position")
        return dict(floor=floor, pair=[a,b], slot=n+5, writes=trial.index, steps=2, declined=2)


def report():
    return dict(schema="stoneage.quest.request-quiz-lab.r1", quiz_blob=quiz.BLOB, walk_blob=walk.BLOB,
                profiles={name: _run(name) for name in PROFILES},
                limits=dict(confirmed=False, crossed=False, pet_awarded=False, live_presence=False,
                            arrival_verified=False, player_write=False))


if __name__ == "__main__":
    print(json.dumps(report(), sort_keys=True))
