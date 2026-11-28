"""The whole main line, played by a bot through commands and ticks only."""

import random
import unittest

from wuxia.engine import Game, new_player
from wuxia.engine.game import quest_log

from .bot import Bot
from .helpers import ATTRS, WORLD


class WalkthroughTest(unittest.TestCase):
    def test_main_line_can_be_finished(self):
        for seed in range(3):
            with self.subTest(seed=seed):
                g = Game(WORLD, new_player(WORLD, "测试", ATTRS), rng=random.Random(seed))
                bot = Bot(g, max_ticks=4000)
                bot.play()
                p = g.player
                self.assertEqual(p.sect, "yunxiu")
                self.assertEqual(p.weapon, "qingfeng_sword")
                self.assertGreaterEqual(p.skills["yunxiu_sword"], 15)
                self.assertTrue(any("云岫三叠" in t for t in bot.texts))
                self.assertLess(bot.ticks, 4000)   # about an hour of play at one tick per second

    def test_chapter_two_can_be_finished(self):
        for seed in range(2):
            with self.subTest(seed=seed):
                g = Game(WORLD, new_player(WORLD, "测试", ATTRS), rng=random.Random(seed))
                bot = Bot(g, max_ticks=8000)
                bot.chapter1()
                bot.chapter2()
                p = g.player
                self.assertTrue(g.met("ch3_ferry"))
                self.assertGreater(p.skills["wuxin_sword"], 0)
                self.assertEqual(p.enabled["force"], "zhihuan")
                self.assertEqual(g.progress, {"join": 3, "yunxiu_past": 4, "back_hill": 3, "road_ahead": 1})
                self.assertIn("鬼面", "".join(bot.texts))

    def test_chapter_three_can_be_finished(self):
        for seed in range(2):
            with self.subTest(seed=seed):
                g = Game(WORLD, new_player(WORLD, "测试", ATTRS), rng=random.Random(seed))
                bot = Bot(g, max_ticks=12000)
                bot.chapter1()
                bot.chapter2()
                bot.chapter3()
                p = g.player
                self.assertTrue(g.met("ch3_done"))
                self.assertEqual(p.sect, "yunxiu")                  # a guest of the palace, not a member
                self.assertIn("ziyuan_book", p.inventory)
                self.assertEqual(g.progress["tianshu"], 5)
                self.assertEqual(g.progress["black_ship"], 4)
                self.assertLess(bot.ticks, 12000)

    def test_chapter_four_can_be_finished(self):
        for seed in range(2):
            with self.subTest(seed=seed):
                g = Game(WORLD, new_player(WORLD, "测试", ATTRS), rng=random.Random(seed))
                bot = Bot(g, max_ticks=16000)
                bot.chapter1()
                bot.chapter2()
                bot.chapter3()
                bot.chapter4()
                p = g.player
                self.assertTrue(g.met("ch4_done"))
                self.assertEqual(p.sect, "yunxiu")                  # helped the temple without joining it
                self.assertIn("zhaokong_book", p.inventory)
                self.assertIn("hanshan_notes", p.inventory)
                self.assertEqual(g.progress["stone_room"], 3)
                self.assertEqual(g.progress["lamp"], 4)             # found the lamp, took him to 戒律院
                self.assertIn("abbot_letter", p.inventory)
                self.assertTrue(any("旧伤" in t for t in bot.texts))   # asked about the stolen wine
                self.assertLess(bot.ticks, 16000)

    def test_the_story_can_be_finished_on_both_roads(self):
        for seed, mercy, ending in ((0, False, 1), (1, False, 3), (0, True, 2)):
            with self.subTest(seed=seed, mercy=mercy):
                g = Game(WORLD, new_player(WORLD, "测试", ATTRS), rng=random.Random(seed))
                bot = Bot(g, max_ticks=30000)
                bot.mercy = mercy
                for chapter in (bot.chapter1, bot.chapter2, bot.chapter3, bot.chapter4, bot.chapter5):
                    chapter()
                p = g.player
                self.assertTrue(g.met("ch5_done"))
                self.assertTrue(g.met("kill:yebo"))
                self.assertIn("xie_token", p.inventory)                  # told the head of the family
                if mercy:                                                # the owl road pays in arts
                    self.assertEqual(g.progress["owl_lamp"], 6)
                    self.assertIn("tangqian_book", p.inventory)
                    self.assertIn("yebo_book", p.inventory)
                else:                                                    # the righteous road had help
                    self.assertEqual(g.progress["xie_guest"], 5)
                    self.assertTrue(any("寂照方丈命我二人前来相助" in t for t in bot.texts))
                self.assertLess(bot.ticks, 24000)
                bot.chapter6(ending)                                     # the last chapter
                self.assertTrue(g.met("ch6_done"))
                self.assertEqual(g.progress["bell"], 6)
                self.assertEqual(g.progress["fisher"], 3)
                self.assertGreaterEqual(p.skills["yanguiyun"], 80)
                self.assertIn("qixing_sword", p.inventory)
                self.assertTrue(any("全书完" in line for line in quest_log(g)))
                self.assertTrue(any("谢家欠的人情，今夜还" in t for t in bot.texts))
                self.assertLess(bot.ticks, 30000)


if __name__ == "__main__":
    unittest.main()
