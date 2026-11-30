"""Auto-training (挂机学艺 / 挂机研读 / 挂机练习): ticks, regen pause, hard caps, and UI."""

import tempfile
import unittest
from pathlib import Path

from wuxia.engine import Game, new_player
from wuxia.engine.save import save_player
from wuxia.engine.skills import AUTO_BATCH, AUTO_BATCH_MAX, auto_batch
from wuxia.ui import menus
from wuxia.ui.app import WuxiaApp
from wuxia.ui.screens import MenuScreen
from wuxia.ui.widgets import ActionBar, LogView, StatusPanel

from .helpers import texts
from .test_duanfu_p0 import DUANFU, duanfu_game
from .test_fuxue_p0_ch1 import FUXUE, fuxue_game


class AutoTrainEngineTest(unittest.TestCase):
    def test_auto_learn_waits_for_jing_and_stops_at_teacher_cap(self):
        # Coach 赵铁山 teaches basic_unarmed up to 25 in fl_dojo
        g = duanfu_game(room="fl_dojo", exp=20000, pot=5000, money=2000,
                        skills={"basic_unarmed": 22})
        g.player.jing = 0  # start with 0 jing to prove it waits instead of stopping!
        out = texts(g.do("学 基本拳脚 挂机"))
        self.assertIn("开始挂机向赵铁山学习", out)
        self.assertEqual(g.training, ("learn", "basic_unarmed"))
        # Tick until it reaches teacher's cap (25) and stops automatically
        log = []
        for _ in range(120):
            log.extend(m.text for m in g.tick())
            if g.training is None:
                break
        self.assertIsNone(g.training)
        self.assertEqual(g.player.skills["basic_unarmed"], 25)
        joined = "\n".join(log)
        self.assertIn("挂机学习：「基本拳脚」升到了 25 级！", joined)
        self.assertIn("学得差不多了", joined)

    def test_auto_learn_stops_at_exp_cap_and_pot_empty(self):
        # Low exp -> stops at exp cap
        g = duanfu_game(room="fl_dojo", exp=0, pot=1000, money=1000,
                        skills={"basic_unarmed": 1})
        out = texts(g.do("learn basic_unarmed auto"))
        self.assertIsNone(g.training)
        self.assertIn("实战经验不足", out)

        # Out of pot -> stops cleanly
        g = duanfu_game(room="fl_dojo", exp=20000, pot=0, money=1000,
                        skills={"basic_unarmed": 1})
        out = texts(g.do("learn basic_unarmed auto"))
        self.assertIsNone(g.training)
        self.assertIn("潜能已经用完了", out)

    def test_auto_read_and_auto_practice_and_stop(self):
        # Auto read manual to cap
        g = duanfu_game(room="fl_inn", exp=50000, pot=4000,
                        inventory={"kaishan_manual": 1}, skills={"kaishan_fist": 42})
        g.do("读 开山拳谱 挂机")
        for _ in range(80):
            g.tick()
            if g.training is None:
                break
        self.assertIsNone(g.training)
        self.assertEqual(g.player.skills["kaishan_fist"], DUANFU.items["kaishan_manual"].cap)

        # Auto practice enabled art up to basic skill cap
        g = duanfu_game(room="fl_inn", exp=50000,
                        skills={"basic_unarmed": 20, "yilu_fist": 18, "basic_force": 30},
                        enabled={"unarmed": "yilu_fist"})
        g.player.neili = g.player.max_neili = 400
        g.do("练 驿路长拳 挂机")
        self.assertEqual(g.training, ("practice", "yilu_fist"))
        for _ in range(80):
            g.tick()
            if g.training is None:
                break
        self.assertIsNone(g.training)
        self.assertEqual(g.player.skills["yilu_fist"], 20)

        # Manual stop cancels active training without error
        g.player.skills["basic_unarmed"] = 30
        g.do("练 驿路长拳 挂机")
        self.assertEqual(g.training, ("practice", "yilu_fist"))
        out = texts(g.do("停"))
        self.assertIsNone(g.training)
        self.assertIn("挂机修习结束", out)

    def test_auto_practice_auto_meditates_when_neili_runs_out_and_resumes(self):
        # Start with 0 neili (and max_neili already at cap): should auto-meditate, refill, resume, and hit cap 25
        g = duanfu_game(room="fl_inn", exp=50000,
                        skills={"basic_unarmed": 25, "yilu_fist": 22, "basic_force": 30},
                        enabled={"unarmed": "yilu_fist"})
        g.player.neili = 0
        out = texts(g.do("练 驿路长拳 挂机"))
        self.assertTrue(g.player.meditating)
        self.assertEqual(g.training, ("practice", "yilu_fist"))
        self.assertIn("暂且盘膝打坐调息", out)
        log = []
        for _ in range(160):
            log.extend(m.text for m in g.tick())
            if g.training is None:
                break
        joined = "\n".join(log)
        self.assertIsNone(g.training)
        self.assertFalse(g.player.meditating)
        self.assertEqual(g.player.skills["yilu_fist"], 25)
        self.assertIn("内力已复，继续挂机练习", joined)
        self.assertNotIn("内功修为已到瓶颈", joined)

    def test_high_level_peerless_auto_train_scales_fast_and_fuxue_cost(self):
        taisu = FUXUE.skills["taisu_force"]
        self.assertEqual(FUXUE.grades[taisu.grade].name, "绝世")
        self.assertEqual(FUXUE.grades[taisu.grade].cost, 2.4)
        self.assertEqual(auto_batch(FUXUE, taisu, 0), AUTO_BATCH)
        self.assertEqual(auto_batch(FUXUE, taisu, 19), AUTO_BATCH)
        self.assertGreater(auto_batch(FUXUE, taisu, 20), AUTO_BATCH)
        self.assertEqual(auto_batch(FUXUE, taisu, 100), AUTO_BATCH_MAX)

        # Lv 100 -> 101 Peerless reading should finish in <= 6 ticks (down from ~33 ticks)
        g = fuxue_game(
            room="ch6_tianyue_inn", exp=200000, pot=5000,
            attrs={"str": 22, "con": 22, "dex": 22, "int": 30},
            skills={"basic_force": 110, "taisu_force": 100},
            inventory={"taisu_complete": 1},
        )
        out = texts(g.do("研读 太素浑天诀全本 挂机"))
        self.assertIn("时间加速", out)
        self.assertIn("倍速", out)
        self.assertIn("时间加速", menus.item_menu(g, "taisu_complete").body)
        ticks = 0
        while g.player.skills["taisu_force"] < 101 and ticks < 10:
            g.tick()
            ticks += 1
        self.assertGreaterEqual(g.player.skills["taisu_force"], 101)
        self.assertLessEqual(ticks, 6)


class AutoTrainUITest(unittest.IsolatedAsyncioTestCase):
    async def test_learn_menu_and_action_bar_show_auto_train_controls(self):
        with tempfile.TemporaryDirectory() as tmp:
            save = Path(tmp) / "save.json"
            p = new_player(DUANFU, "旅人", {"str": 16, "con": 16, "dex": 16, "int": 20})
            p.room = "fl_dojo"
            p.exp, p.pot, p.money = 10000, 1000, 500
            save_player(p, save)
            app = WuxiaApp(DUANFU, save)
            async with app.run_test(size=(120, 36)) as pilot:
                await pilot.pause()
                g = app.game
                coach_iid = next(m.iid for m in g.mobs_here() if m.npc.id == "coach")
                # Before starting: menu offers 挂机学, stop button hidden
                m = menus.learn_menu(g, coach_iid)
                self.assertIn("挂机学", m.body)
                self.assertFalse(app.query_one("#act-stop").display)
                # Start auto learn: menu flips to 停止挂机, status & action bar update
                app.run_command("learn basic_unarmed auto")
                await pilot.pause()
                self.assertEqual(g.training, ("learn", "basic_unarmed"))
                m2 = menus.learn_menu(g, coach_iid)
                self.assertIn("停止挂机", m2.body)
                self.assertIn("时间加速 10倍速", m2.body)
                self.assertTrue(app.query_one("#act-stop").display)
                status = str(app.query_one(StatusPanel).render())
                self.assertIn("正在挂机学习", status)
                self.assertIn("时间加速 10倍速", status)
                # Clicking #act-stop stops it
                await pilot.click("#act-stop")
                await pilot.pause()
                self.assertIsNone(g.training)
                self.assertFalse(app.query_one("#act-stop").display)

    async def test_book_menu_updates_button_and_feedback_when_pot_runs_out(self):
        with tempfile.TemporaryDirectory() as tmp:
            save = Path(tmp) / "save.json"
            p = new_player(DUANFU, "旅人", {"str": 16, "con": 16, "dex": 16, "int": 24})
            p.room = "fl_inn"
            p.exp, p.pot = 50000, 12
            p.inventory["duanbei_manual"] = 1
            save_player(p, save)
            app = WuxiaApp(DUANFU, save)
            async with app.run_test(size=(120, 36)) as pilot:
                await pilot.pause()
                app.action_item("duanbei_manual")
                await pilot.pause()
                # Click 挂机研读 (opt-2): consumes 10 pot on start, 2 left -> still training
                await pilot.click("#opt-2")
                await pilot.pause()
                self.assertEqual(app.game.training, ("read", "duanbei_manual"))
                self.assertEqual(str(app.screen.query_one("#opt-2").label), "停止挂机")
                # Next tick exhausts remaining 2 pot -> stops training and updates open popup in place!
                app._tick()
                await pilot.pause()
                self.assertIsNone(app.game.training)
                self.assertEqual(str(app.screen.query_one("#opt-2").label), "挂机研读")
                fb = str(app.screen.query_one("#menu-feedback").render())
                self.assertIn("潜能已经用完了", fb)

    async def test_log_and_feedback_box_auto_scroll_during_auto_training(self):
        with tempfile.TemporaryDirectory() as tmp:
            save = Path(tmp) / "save.json"
            p = new_player(DUANFU, "旅人", {"str": 16, "con": 16, "dex": 16, "int": 24})
            p.room = "fl_dojo"
            p.exp, p.pot, p.money = 50000, 5000, 2000
            save_player(p, save)
            app = WuxiaApp(DUANFU, save)
            async with app.run_test(size=(100, 18)) as pilot:
                await pilot.pause()
                log_view = app.query_one(LogView)
                coach_iid = next(m.iid for m in app.game.mobs_here() if m.npc.id == "coach")
                # Open learn menu, start auto-learning, and tick until cap (fills both popup & main log!)
                app.push_screen(MenuScreen(lambda: menus.learn_menu(app.game, coach_iid)))
                await pilot.pause()
                app.screen.action_run("learn basic_unarmed auto")
                await pilot.pause()
                for _ in range(60):
                    app._tick()
                    await pilot.pause()
                    if app.game.training is None:
                        break
                await pilot.pause()
                # Popup feedback box scrolled to bottom on tick messages
                fb_box = app.screen.query_one("#menu-feedback-box")
                self.assertEqual(fb_box.scroll_y, fb_box.max_scroll_y)
                # Close popup: main LogView is also anchored at the very bottom!
                await pilot.press("escape")
                await pilot.pause()
                self.assertGreater(log_view.max_scroll_y, 0)
                self.assertEqual(log_view.scroll_y, log_view.max_scroll_y)


if __name__ == "__main__":
    unittest.main()
