"""The whole main line, played by a bot through commands and ticks only."""

import random
import unittest

from wuxia.engine import Game, new_player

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


if __name__ == "__main__":
    unittest.main()
