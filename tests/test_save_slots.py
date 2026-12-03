"""Multi-slot manual save/load (存档 1..5 / 读档 1..5 & UI 存/读档 menu)."""

import tempfile
import unittest
from pathlib import Path

from wuxia.engine import new_player
from wuxia.engine.save import load_player, played_label, save_player, slot_path, slot_summary
from wuxia.ui import menus
from wuxia.ui.app import WuxiaApp

from .helpers import texts
from .test_chapter5 import fight_out
from .test_duanfu_ch4 import endgame_hero
from .test_duanfu_p0 import DUANFU


class SaveSlotsEngineTest(unittest.TestCase):
    def test_save_before_climax_play_ending_2_then_reload_for_ending_3(self):
        with tempfile.TemporaryDirectory() as tmp:
            save_path = Path(tmp) / "duanfu.save.json"
            g = endgame_hero("heisha", room="bj_inner_hall")
            g.save_path = save_path

            # Save slot 1 right before confronting 韩牧之
            out = texts(g.do("存档 1"))
            self.assertIn("存档位 1", out)
            self.assertIn("兵部密院正堂", out)

            # Empty slot refuses cleanly
            self.assertIn("还是空的", texts(g.do("读档 2")))

            # Play through Ending 2 (孤刃沉沙)
            g.do("问 韩牧之 问罪")
            g.do("答 2")
            g.do("杀 韩牧之")
            fight_out(g)
            self.assertTrue(g.met("ending_blade"))
            self.assertEqual(g.mobs_here(), [])

            # Reload slot 1 -> back before 韩牧之 with 韩牧之 alive and ready for Ending 3!
            out = texts(g.do("读档 1"))
            self.assertIn("已读取存档位 1", out)
            self.assertFalse(g.met("ending_blade"))
            self.assertFalse(g.met("kill:hanmuzhi"))
            self.assertIn("hanmuzhi", [m.npc.id for m in g.mobs_here()])
            g.do("问 韩牧之 问罪")
            g.do("答 3")
            g.do("杀 韩牧之")
            fight_out(g)
            self.assertTrue(g.met("ending_seal"))
            self.assertTrue(g.met("ch4_done"))


class PlayedTimeTest(unittest.TestCase):
    def test_slot_shows_time_played_and_load_restores_it(self):
        self.assertEqual(played_label(59), "已玩 0分钟")
        self.assertEqual(played_label(3 * 3600 + 5 * 60), "已玩 3小时05分")
        with tempfile.TemporaryDirectory() as tmp:
            g = endgame_hero("heisha", room="bj_inner_hall")
            g.save_path = Path(tmp) / "duanfu.save.json"
            start = g.player.played
            for _ in range(125):
                g.tick()
            self.assertEqual(g.player.played, start + 125)
            g.do("存档 1")
            self.assertIn(played_label(start + 125), slot_summary(slot_path(g.save_path, 1), g.world))
            for _ in range(60):
                g.tick()
            g.do("读档 1")
            self.assertEqual(g.player.played, start + 125)
            save_player(g.player, g.save_path)
            self.assertEqual(load_player(g.save_path).played, start + 125)


class SaveSlotsUITest(unittest.IsolatedAsyncioTestCase):
    async def test_save_menu_opens_saves_slot_and_reloads(self):
        with tempfile.TemporaryDirectory() as tmp:
            save = Path(tmp) / "duanfu.save.json"
            p = new_player(DUANFU, "断刀", {"str": 20, "con": 20, "dex": 20, "int": 20})
            p.room = "fl_inn"
            p.exp = 12345
            save_player(p, save)
            app = WuxiaApp(DUANFU, save)
            async with app.run_test(size=(120, 36)) as pilot:
                await pilot.pause()
                # Open 存/读档 menu from bottom action bar
                await pilot.click("#act-save")
                await pilot.pause()
                m1 = menus.save_menu(app.game)
                self.assertIn("存档位 1", m1.body)
                self.assertIn("（空）", m1.body)
                # Save into slot 1 inside menu -> menu shows slot summary and 读取 link
                app.screen.action_run("save 1")
                await pilot.pause()
                m2 = menus.save_menu(app.game)
                self.assertIn("断刀", m2.body)
                self.assertIn("风雪客栈", m2.body)
                self.assertIn("读取", m2.body)
                # Close menu, walk away, then load slot 1 -> returns to fl_inn!
                await pilot.press("escape")
                await pilot.pause()
                app.run_command("east")
                self.assertEqual(app.game.player.room, "fl_street")
                app.run_command("load 1")
                await pilot.pause()
                self.assertEqual(app.game.player.room, "fl_inn")

    async def test_delete_slot_asks_first_then_empties_it(self):
        with tempfile.TemporaryDirectory() as tmp:
            save = Path(tmp) / "duanfu.save.json"
            save_player(new_player(DUANFU, "断刀", {"str": 20, "con": 20, "dex": 20, "int": 20}), save)
            app = WuxiaApp(DUANFU, save)
            async with app.run_test(size=(120, 36)) as pilot:
                await pilot.pause()
                await pilot.click("#act-save")
                await pilot.pause()
                app.screen.action_run("save 2")
                await pilot.pause()
                self.assertNotIn("经验", menus.save_menu(app.game).body)
                self.assertIn("app.delete_slot(2)", menus.save_menu(app.game).body)
                slot = save.with_suffix(".slot2.json")
                # Cancelling keeps the slot
                app.action_delete_slot(2)
                await pilot.pause()
                await pilot.click("#no")
                await pilot.pause()
                self.assertTrue(slot.exists())
                # Confirming deletes it, and the save menu redraws with the slot empty
                app.action_delete_slot(2)
                await pilot.pause()
                await pilot.click("#yes")
                await pilot.pause()
                self.assertFalse(slot.exists())
                body = str(app.screen.query_one("#menu-body").render())
                self.assertNotIn("app.delete_slot(2)", menus.save_menu(app.game).body)
                self.assertNotIn("断刀", body.split("存档位 2")[1].split("存档位 3")[0])


if __name__ == "__main__":
    unittest.main()
