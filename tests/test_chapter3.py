"""Chapter 3 「天枢剑宫」: the boat to 江陵, the sword palace's trial, quest rewards, sparring."""

import random
import unittest

from wuxia.engine import combat
from wuxia.engine.game import quest_log

from .helpers import WORLD, make_game, mob, texts
from .test_encounters import Lucky

CH2 = ["ch2_done", "kill:guimian", "ch2_letter", "kill:yexiao_spy"]


def ch3_game(**kw):
    """A 云岫 disciple who has finished chapter 2 and still carries the 夜枭令."""
    flags, obtained = kw.pop("flags", []), kw.pop("obtained", [])
    return make_game(sect="yunxiu", flags=CH2 + flags, obtained=["token", "yexiao_token", *obtained],
                     inventory={"yexiao_token": 1, **kw.pop("inventory", {})}, **kw)


class BoatTest(unittest.TestCase):
    def test_the_ferryman_takes_you_to_jiangling(self):
        g = ch3_game(room="ferry")
        self.assertIn("不开船", texts(g.do("东")))
        self.assertIn("上船吧", texts(g.do("问 老艄公 江陵")))
        g.do("东")
        out = texts(g.do("东"))
        self.assertEqual(g.player.room, "jl_dock")
        self.assertIn("江陵城就在眼前", out)
        self.assertNotIn("【奇遇】", out)                     # a story beat, not an encounter
        self.assertIn("event:jiangling", g.player.flags)
        self.assertEqual(g.progress["road_ahead"], 2)
        self.assertIn("tianshu", g.progress)

    def test_an_old_save_that_already_asked_gets_the_boat(self):
        g = ch3_game(room="ferry", flags=["ch3_ferry"])         # asked before chapter 3 existed
        self.assertIn("上船吧", texts(g.do("问 老艄公 江陵")))
        g.do("东")
        self.assertEqual(g.player.room, "boat")


class TrialTest(unittest.TestCase):
    def test_from_the_token_to_the_trial(self):
        g = ch3_game(room="jg_gate", flags=["event:jiangling"])
        self.assertIn("外客止步", texts(g.do("北")))
        self.assertIn("脸色一变", texts(g.do("问 剑宫守山弟子 夜枭令")))
        g.do("北")
        self.assertEqual(g.player.room, "jg_hall")
        out = texts(g.do("问 裴衡 夜枭堂"))
        self.assertIn("【第三章 · 天枢剑宫】", out)
        self.assertIn("ch3_trial", g.player.flags)
        self.assertNotIn("【第三章", texts(g.do("问 裴衡 夜枭堂")))   # not replayed

    def test_qinzhao_waits_for_the_trial_and_yields_when_beaten(self):
        g = ch3_game(room="jg_yard")
        self.assertNotIn("qinzhao", [m.npc.id for m in g.mobs_here()])
        g.player.flags.append("ch3_trial")
        q = mob(g, "qinzhao")
        g.fighting, q.hp = [q.iid], 0
        combat._check_dead(g)
        out = texts(g._flush())
        self.assertIn("秦某输了", out)
        self.assertNotIn("再也起不来了", out)
        self.assertIn("kill:qinzhao", g.player.flags)

    def test_guests_learn_from_the_elder_without_joining(self):
        g = ch3_game(room="jg_gate", flags=["ch3_audience", "ch3_trial", "kill:qinzhao"], money=100,
                     skills={"basic_sword": 10})
        self.assertIn("客卿", texts(g.do("西")))
        g.do("北")
        g.do("问 裴衡 试剑")
        self.assertIn("jg_guest", g.player.flags)
        g.do("南")
        g.do("西")
        self.assertEqual(g.player.room, "jg_guests")
        g.do("学 翼轸剑法 5")
        self.assertGreater(g.player.skills.get("yizhen_sword", 0), 0)
        self.assertEqual(g.player.sect, "yunxiu")


class BlackShipTest(unittest.TestCase):
    def test_the_fisherman_shows_guests_the_way(self):
        g = ch3_game(room="jl_bank")
        self.assertIn("眼花", texts(g.do("问 渔父 黑船")))
        self.assertNotIn("ch3_ship", g.player.flags)
        g.player.flags.append("jg_guest")
        g.do("问 渔父 黑船")
        g.do("东")
        g.fighting = []                                       # the river bandit
        g.do("东")
        self.assertEqual(g.player.room, "black_ship")
        self.assertIn("黑船舵主", [m.name for m in g.mobs_here()])

    def test_the_waist_token_is_qinzhaos(self):
        g = ch3_game(room="jg_hall", flags=["jg_guest", "ch3_trial"], obtained=["longguang_book", "qin_tag"],
                     inventory={"qin_tag": 1})
        out = texts(g.do("问 裴衡 龙光剑谱"))
        self.assertIn("你先去问问他吧", out)                       # not before 秦照 has owned up
        self.assertNotIn("ch3_done", g.player.flags)
        g.player.room = "jg_yard"
        self.assertIn("是我在藏剑阁值夜", texts(g.do("问 秦照 腰牌")))
        g.player.room = "jg_hall"
        self.assertIn("在殿外跪了一夜", texts(g.do("问 裴衡 龙光剑谱")))
        self.assertTrue(g.met("ch3_done"))

    def test_the_manual_comes_back_with_a_reward_once(self):
        g = ch3_game(room="jg_hall", flags=["jg_guest", "ch3_qz_confess"], obtained=["longguang_book"])
        out = texts(g.do("问 裴衡 龙光剑谱"))
        self.assertIn("裴衡把紫垣心法交给了你", out)
        self.assertIn("【第三章 · 天枢剑宫 完】", out)
        self.assertEqual(g.player.inventory["ziyuan_book"], 1)
        self.assertNotIn("交给了你", texts(g.do("问 裴衡 龙光剑谱")))
        self.assertEqual(g.player.inventory["ziyuan_book"], 1)
        self.assertIn("【北上】", quest_log(g)[0])                 # on to the next chapter


class RespawnTest(unittest.TestCase):
    def test_knocked_out_near_jiangling_you_wake_up_in_the_city(self):
        g = ch3_game(room="reeds")
        g.player.hp = 0
        combat._player_down(g)
        self.assertEqual(g.player.room, "jl_pharmacy")
        g = ch3_game(room="pine_valley")
        combat._player_down(g)
        self.assertEqual(g.player.room, "inn")


class EncounterTest(unittest.TestCase):
    def test_the_twin_swords_need_the_tale_and_the_dragon_sword(self):
        g = ch3_game(room="jl_bank")
        g.rng = Lucky()
        g.do("南")
        self.assertNotIn("yanjin_book", g.player.inventory)
        g.do("北")
        g.player.flags.append("ask:storyteller:双剑")
        g.player.skills["longguang_sword"] = 1
        out = texts(g.do("南"))
        self.assertIn("【奇遇】", out)
        self.assertIn("yanjin_book", g.player.inventory)


class ShopAndSparringTest(unittest.TestCase):
    def test_wandering_arts_are_on_sale_and_taught(self):
        g = ch3_game(room="jl_books", money=1000)
        g.do("买 沙鸥身法图")
        self.assertIn("shaou_manual", g.player.inventory)
        g.do("研读 沙鸥身法图 3")
        self.assertGreater(g.player.skills.get("shaou_step", 0), 0)
        g.do("西")
        g.do("南")
        g.do("东")                                           # 江堤, the fisherman
        g.do("学 沧浪掌 3")
        self.assertGreater(g.player.skills.get("canglang_palm", 0), 0)

    def test_the_city_smithy_sells_better_gear_than_the_town(self):
        g = ch3_game(room="jl_north", money=1000)
        g.do("西")
        self.assertEqual(g.player.room, "jl_smithy")
        g.do("买 百炼钢剑")
        g.do("买 锁子甲")
        g.do("装备 百炼钢剑")
        g.do("穿 锁子甲")
        p, items = g.player, WORLD.items
        self.assertEqual((p.weapon, p.armor, p.money), ("fine_sword", "chain_armor", 150))
        self.assertGreater(items["fine_sword"].damage, items["qingfeng_sword"].damage)
        self.assertGreater(items["chain_armor"].defense, items["tiger_vest"].defense)
        self.assertGreater(items["jg_sword"].damage, items["fine_sword"].damage)   # the rare drop stays best

    def test_river_bandits_carry_80_to_100_silver_on_average(self):
        bandit = WORLD.npcs["shuifei"]
        purse = dict(bandit.loot)["fat_purse"]
        silver = (bandit.money // 2 + bandit.money) / 2          # what is found on them is random
        self.assertTrue(80 <= silver + purse * WORLD.items["fat_purse"].money <= 100)

    def test_the_bandit_chief_turns_up_only_now_and_then(self):
        class Unlucky(random.Random):
            def random(self):
                return 0.99
        g = ch3_game(room="reeds")
        g.rng = Unlucky()
        chief = next(m for m in g.mobs.values() if m.npc.id == "shuifei_chief")
        chief.alive, chief.respawn_in = False, 1
        g.fighting = []
        g.tick()
        self.assertFalse(chief.alive)                           # not this time: try again later
        self.assertEqual(chief.respawn_in, chief.npc.respawn)
        g.rng = Lucky()
        chief.respawn_in = 1
        out = texts(g.tick())
        chief = next(m for m in g.mobs.values() if m.npc.id == "shuifei_chief")
        self.assertTrue(chief.alive)
        self.assertIn("过江鳄提着雁翎刀跳了下来", out)
        self.assertNotIn(chief.iid, g.fighting)                 # he waits for the player to start it
        g.do(f"kill {chief.iid}")
        chief.hp = 1
        for _ in range(20):
            if not g.fighting:
                break
            g.tick()
        here = g.ground.get("reeds", {})
        self.assertTrue({"fat_purse", "zijin_dan", "wuxi_armor", "qianduixue_book"} <= set(here))
        self.assertGreater(WORLD.items["wuxi_armor"].defense, WORLD.items["chain_armor"].defense)

    def test_opening_purses(self):
        g = ch3_game(money=0, inventory={"fat_purse": 3})
        self.assertIn("200 两银子", g.describe_item(WORLD.items["fat_purse"]))
        self.assertIn("400 两", texts(g.do("打开 鼓鼓的钱袋 2")))
        self.assertEqual((g.player.money, g.player.inventory["fat_purse"]), (400, 1))
        g.do("open fat_purse 5")                              # more than there are: opens what is left
        self.assertEqual(g.player.money, 600)
        self.assertNotIn("fat_purse", g.player.inventory)
        self.assertIn("没有能打开", texts(g.do("打开 鼓鼓的钱袋")))
        self.assertIn("没有能打开", texts(g.do("打开 夜枭令")))

    def test_sparring_partners_come_back_and_can_drop_the_step_manual(self):
        g = ch3_game(room="jg_yard")
        g.rng = Lucky()
        d = mob(g, "jg_disciple")
        g.fighting, d.hp = [d.iid], 0
        combat._check_dead(g)
        out = texts(g._flush())
        self.assertIn("承让", out)
        self.assertIn("孤鹜步图谱", out)
        self.assertEqual(WORLD.npcs["jg_disciple"].respawn, 30)


if __name__ == "__main__":
    unittest.main()
