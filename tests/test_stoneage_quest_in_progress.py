from types import SimpleNamespace as NS
import unittest
from unittest.mock import Mock,patch

from tools import stoneage_quest_in_progress as guard


def session(home,*active):
    return NS(contract_id="stoneage.recovered25.local-first-bootstrap.r1",world_profile="recovered25",
              hometown_ordinal=home,world_flags=frozenset(f"quest:{q}:{home}:active" for q in active))


def desktop(state):
    return NS(session=state,npc_visuals=object(),status=Mock(),_position_label=lambda:"当前位置")


def notice(app):
    app.status.set.assert_called_once()
    return app.status.set.call_args.args[0]


class HandoverGuidance(unittest.TestCase):
    def test_pickup_then_delivery_after_readback(self):
        for home in (3,4):
            app=desktop(session(home,1))
            pickup=NS(home=home,phase="active",status="待取件",route=[NS(end=(11,2,3),title="取件")])
            carrying=NS(home=home,phase="carrying",status="待交付",route=[NS(end=(22,4,5),title="交付")])
            with patch.object(guard,"_entry",side_effect=[pickup,carrying]) as lookup:
                self.assertTrue(guard.protect(app))
                self.assertIn("11（2,3）取件",notice(app))
                app.status.reset_mock()
                loaded=session(home,1)
                app.session=loaded
                self.assertTrue(guard.protect(app))
                self.assertIs(app.session,loaded)
                lookup.assert_called_with(app.npc_visuals,loaded,True)
                self.assertIn("22（4,5）交付",notice(app))
                self.assertNotIn("取件",notice(app))

    def test_next_step_uses_verified_journal(self):
        app=desktop(session(3,6,7))
        step=NS(home=3,phase=4,followup=None,status="待交付",route=[NS(end=(88,1,2),title="交付")])
        with patch.object(guard,"_entry",return_value=step):
            self.assertTrue(guard.protect(app))
        self.assertIn("88（1,2）交付",notice(app))

    def test_ready_and_accepted_cannot_share_a_prompt(self):
        for home in (3,4):
            ready=NS(home=home,phase=7,followup="ready",followup_route=[NS(end=(5,2,1),title="接取17号")])
            active=NS(home=home,phase=7,followup="active")
            app=desktop(session(home,6))
            with patch.object(guard,"_entry",side_effect=[ready,active]), patch.object(
                    guard,"_missing",return_value=(10,12)) as missing:
                self.assertTrue(guard.protect(app))
                self.assertIn("接取17号",notice(app))
                missing.assert_not_called()
                app.status.reset_mock()
                app.session=session(home,6,17)
                flags=app.session.world_flags
                self.assertTrue(guard.protect(app))
                self.assertIn("10、12",notice(app))
                self.assertIn("暂未开放",notice(app))
                self.assertNotIn("接取17号",notice(app))
                self.assertIs(flags,app.session.world_flags)
                missing.assert_called_once_with(app.session)

    def test_material_ids_never_authorize_transit(self):
        app=desktop(session(4,6,17))
        with patch.object(guard,"_entry",return_value=NS(home=4,phase=7,followup="active")),\
                patch.object(guard,"_missing",return_value=()):
            self.assertTrue(guard.protect(app))
        self.assertNotIn("还缺",notice(app))
        self.assertIn("暂未开放",notice(app))

    def test_missing_or_foreign_advice_keeps_the_guard(self):
        app=desktop(session(4,6,17))
        for obj in (None,NS(home=3),NS(home=4,phase=7,followup="ready"),ValueError("not bound")):
            app.status.reset_mock()
            with patch.object(guard,"_entry",side_effect=[obj]),patch.object(guard,"_missing") as missing:
                self.assertTrue(guard.protect(app))
                self.assertEqual(notice(app),"当前位置 | "+guard.restriction(app.session))
                missing.assert_not_called()

    def test_stale_advice_is_discarded(self):
        app=desktop(session(3,1))
        def reload(*args):
            app.session=session(3,1)
            return NS(home=3,phase="active",status="草稿",route=[NS(end=(1,2,3),title="旧步骤")])
        with patch.object(guard,"_entry",side_effect=reload):
            self.assertTrue(guard.protect(app))
        self.assertNotIn("旧步骤",notice(app))
        self.assertIn("重新打开",notice(app))

    def test_no_work_outside_protected_handover(self):
        with patch.object(guard,"_entry") as lookup:
            for state in (None,session(3),session(3,17),session(2,6),session(4,2)):
                app=desktop(state)
                self.assertFalse(guard.protect(app))
                app.status.set.assert_not_called()
            for home in (1,2):
                app=desktop(session(home,2))
                self.assertTrue(guard.protect(app))
                self.assertEqual(notice(app),"当前位置 | "+guard.restriction(app.session))
            lookup.assert_not_called()
