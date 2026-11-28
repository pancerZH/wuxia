import tempfile
import unittest
from pathlib import Path

from wuxia.engine.commands import parse
from wuxia.engine.save import load_player, save_player

from .helpers import make_game, texts


class ParseTest(unittest.TestCase):
    def test_directions_and_aliases(self):
        self.assertEqual(parse("北"), ("go", ["north"]))
        self.assertEqual(parse("n"), ("go", ["north"]))
        self.assertEqual(parse("go east"), ("go", ["east"]))
        self.assertEqual(parse("看 店小二"), ("look", ["店小二"]))
        self.assertEqual(parse("买 金创药 3"), ("buy", ["金创药", "3"]))

    def test_chinese_verb_without_space(self):
        self.assertEqual(parse("学基本剑法 10"), ("learn", ["基本剑法", "10"]))
        self.assertEqual(parse("看店小二"), ("look", ["店小二"]))

    def test_unknown(self):
        self.assertEqual(parse("飞"), (None, []))
        self.assertIn("什么", texts(make_game().do("飞")))


class MoveAndLookTest(unittest.TestCase):
    def test_walk_through_town(self):
        g = make_game()
        g.do("东")
        self.assertEqual(g.player.room, "street_w")
        g.do("n")
        self.assertEqual(g.player.room, "wuguan")
        self.assertIn("没有路", texts(g.do("北")))
        self.assertEqual(g.player.room, "wuguan")

    def test_look(self):
        g = make_game()
        out = texts(g.do("look"))
        self.assertIn("醉月客栈", out)
        self.assertIn("店小二", out)
        self.assertIn("东（青石街）", out)
        self.assertIn("一位须发花白的老人", texts(g.do("看 老镖头")))
        self.assertIn("肉包子", texts(g.do("看 肉包子")))


class TravelTest(unittest.TestCase):
    def test_walk_back_to_a_place_already_visited(self):
        g = make_game()
        for d in ["东", "北", "南", "东"]:                   # 青石街, 武馆, back, on east
            g.do(d)
        here = g.player.room
        out = texts(g.do("去往 醉月客栈"))
        self.assertEqual(g.player.room, "inn")
        self.assertIn("你经过青石街，来到了「醉月客栈」", out)
        g.do("去 武馆")                                      # part of a name is enough
        self.assertEqual(g.player.room, "wuguan")
        self.assertIn(here, g.player.visited)

    def test_only_known_places_and_open_ways(self):
        g = make_game()
        self.assertIn("没去过", texts(g.do("去往 武馆")))
        self.assertIn("就在", texts(g.do("去往 醉月客栈")))
        self.assertIn("你要去哪里", texts(g.do("去往")))
        g.do("去 东")                                        # a direction still works
        self.assertEqual(g.player.room, "street_w")
        g.player.visited.append("boat")                     # been there, but the ferry is shut now
        self.assertIn("没有路", texts(g.do("去往 客船")))

    def test_stops_when_set_upon_on_the_way(self):
        g = make_game(room="jl_bank", sect="yunxiu", flags=["ch3_ship", "jg_guest"])
        g.player.visited += ["jl_bank", "reeds", "black_ship"]
        out = texts(g.do("去往 黑船"))
        self.assertEqual(g.player.room, "reeds")             # the river bandit jumps out
        self.assertTrue(g.fighting)
        self.assertLess(out.index("来到了「芦苇荡」"), out.index("这片水是老子的地盘"))
        self.assertIn("战斗中", texts(g.do("去往 江堤")))

    def test_old_saves_know_the_places_in_reach(self):
        from wuxia.engine import Game
        from .helpers import WORLD
        g = make_game()
        p = g.player
        p.visited = []
        p.room = "ferry"
        g = Game(WORLD, p)
        self.assertIn("inn", p.visited)
        self.assertIn("main_hall", p.visited)
        self.assertNotIn("pine_valley", p.visited)            # behind the story so far
        self.assertNotIn("boat", p.visited)                  # the ferry is not open yet
        self.assertNotIn("yunshen", p.visited)               # nor the hidden path


class ItemTest(unittest.TestCase):
    def test_get_wield_drop(self):
        g = make_game(room="wuguan")
        self.assertIn("竹剑", texts(g.do("捡 竹剑")))
        self.assertEqual(g.player.inventory["bamboo_sword"], 1)
        g.do("装备 竹剑")
        self.assertEqual(g.player.weapon, "bamboo_sword")
        g.do("丢 竹剑")
        self.assertEqual(g.player.weapon, "")
        self.assertNotIn("bamboo_sword", g.player.inventory)
        self.assertEqual(g.ground_here()["bamboo_sword"], 1)

    def test_eat_heals(self):
        g = make_game(hp=50)
        g.do("吃 肉包子")
        self.assertEqual(g.player.hp, 75)
        self.assertEqual(g.player.inventory["baozi"], 2)

    def test_buy_and_sell(self):
        g = make_game(room="pharmacy", money=30)
        g.do("买 金创药 2")
        self.assertEqual(g.player.inventory["jinchuang"], 2)
        self.assertEqual(g.player.money, 6)
        self.assertIn("不够", texts(g.do("买 回气丹")))
        g.do("卖 金创药")
        self.assertEqual(g.player.money, 12)
        g.player.inventory["token"] = 1
        self.assertIn("不敢收", texts(g.do("卖 云岫令")))


class TalkTest(unittest.TestCase):
    def test_talk_and_ask(self):
        g = make_game()
        self.assertIn("店小二说道", texts(g.do("交谈 店小二")))
        self.assertIn("过山虎", texts(g.do("问 老镖头 山贼")))
        self.assertIn("过山虎", texts(g.do("ask old_escort about 山贼")))
        self.assertIn("不清楚", texts(g.do("问 老镖头 天气")))


class SaveTest(unittest.TestCase):
    def test_round_trip(self):
        g = make_game(room="wuguan", money=42)
        g.do("学 基本剑法 3")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "s.json"
            g.save_path = path
            self.assertIn("已保存", texts(g.do("存档")))
            p = load_player(path)
        self.assertEqual(p.room, "wuguan")
        self.assertEqual(p.skills, g.player.skills)
        self.assertEqual(p.money, g.player.money)
        self.assertEqual(p.inventory, g.player.inventory)

    def test_save_does_not_keep_meditation(self):
        g = make_game()
        g.player.meditating = True
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "s.json"
            save_player(g.player, path)
            self.assertFalse(load_player(path).meditating)


if __name__ == "__main__":
    unittest.main()
