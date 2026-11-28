"""Story machinery added for chapter 4's rework: quest rewards, replies, handing things over,
weak spots, and how spoken lines are told."""

import random
import shutil
import tempfile
import unittest
from pathlib import Path

from wuxia.engine import Game, WorldError, load_world
from wuxia.engine.loader import WORLDS_DIR
from wuxia.engine.text import said

from .helpers import WORLD, make_game, texts
from .test_chapter4 import LAMP, ch4_game


class QuestRewardTest(unittest.TestCase):
    def test_only_a_finished_quest_pays_and_only_once(self):
        g = make_game(room="inn")
        exp, pot, money = g.player.exp, g.player.pot, g.player.money
        self.assertNotIn("你获得了", texts(g.do("问 老镖头 山贼")))     # a step of 拜入云岫, no pay
        self.assertEqual((g.player.exp, g.player.pot, g.player.money), (exp, pot, money))
        g.add_item("token")
        g.player.sect = "yunxiu"
        out = texts(g.do("看"))
        self.assertIn("「拜入云岫」完成", out)
        self.assertIn("你获得了 350 点经验、180 点潜能、50 两银子。", out)
        self.assertEqual(g.player.exp, exp + 350)
        g.do("看")
        again = Game(WORLD, g.player, rng=random.Random(0))     # loading a save pays nothing again
        again.do("看")
        self.assertEqual(g.player.exp, exp + 350)

    def test_talking_to_the_wounded_messenger_pays_nothing(self):
        g = ch4_game(room="bd_teahouse", flags=["event:ch4_teahouse"])
        exp = g.player.exp
        self.assertNotIn("你获得了", texts(g.do("问 楚原 报信")))
        self.assertEqual(g.player.exp, exp)

    def test_a_quest_finished_in_one_go_pays_once(self):
        g = ch4_game(room="dj_hall", flags=["event:ch4_teahouse", "ch4_messenger", "ch4_gate", "ch4_doubt"])
        before = g.player.exp
        g.player.flags += ["ch4_clue1", "ch4_clue2", "kill:juefei", "ch4_proof"]
        g.do("看")
        self.assertEqual(g.player.exp - before, 5300)    # 大觉禅寺 done; 后山石室 only begun


class HasTest(unittest.TestCase):
    def test_has_means_in_the_bag_now(self):
        g = make_game(inventory={"token": 1})
        self.assertTrue(g.met("has:token"))
        g.remove_item("token")
        self.assertFalse(g.met("has:token"))
        self.assertTrue(g.met("item:token"))          # once had it still counts for item:


class ReplyTest(unittest.TestCase):
    def confessing(self):
        g = ch4_game(room="dj_gate", flags=LAMP + ["ch4_lamp_a", "ch4_lamp_b"])
        g.do("问 明净 灯")
        return g

    def test_nobody_waiting(self):
        g = make_game(room="inn")
        self.assertIn("没有人在等你回答", texts(g.do("答 1")))

    def test_reply_by_number_or_words(self):
        g = self.confessing()
        self.assertIn("你要怎么回答", texts(g.do("答 3")))
        self.assertEqual(len(g.replies()), 2)                      # a wrong answer changes nothing
        out = texts(g.do("答 妹妹"))
        self.assertIn("你说道：「你妹妹现在在哪里？」", out)
        self.assertIn("1.你走吧，去救你妹妹。", out)                 # the next choice
        self.assertIn("ch4_meihua", g.player.flags)

    def test_walking_away_or_asking_something_else_drops_the_choice(self):
        g = self.confessing()
        g.do("南")
        self.assertEqual(g.replies(), [])
        g.do("北")
        g.do("问 明净 夜枭堂")
        self.assertEqual(g.replies(), [])
        g.do("问 明净 灯")                                          # asking again brings it back
        self.assertEqual(len(g.replies()), 2)


class CheckTest(unittest.TestCase):
    def test_handing_over_needs_has_and_replies_need_labels(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "w"
            shutil.copytree(WORLDS_DIR / "yunxiu", folder)
            npcs = folder / "npcs.toml"
            text = npcs.read_text(encoding="utf-8")
            text = text.replace('need = ["has:xuelian_dan"]\ntakes', 'need = []\ntakes')
            text = text.replace('label = "跟我去戒律院领罚。"\nsets = ["ch4_lamp_judged", "ch4_lamp_jielv"]\n'
                                'text = "（明净慢慢', 'sets = ["ch4_lamp_judged", "ch4_lamp_jielv"]\ntext = "（明净慢慢')
            npcs.write_text(text, encoding="utf-8")
            with self.assertRaises(WorldError) as ctx:
                load_world(str(folder))
        problems = "\n".join(ctx.exception.problems)
        self.assertIn("npc chuyuan topic 伤势: takes 'xuelian_dan' without needing 'has:xuelian_dan'", problems)
        self.assertIn("npc zhike topic 灯 reply '': a reply needs a label", problems)


class SaidTest(unittest.TestCase):
    def test_actions(self):
        self.assertEqual(said("顾远山", "说道", "（展信细看）好。"), "顾远山展信细看，说道：「好。」")
        self.assertEqual(said("明净", "说道", "（明净怔了怔）……在临川。"), "明净怔了怔，说道：「……在临川。」")
        self.assertEqual(said("寂默", "说道", "（香板在你面前停了停，又走开了。）"), "香板在你面前停了停，又走开了。")


if __name__ == "__main__":
    unittest.main()
