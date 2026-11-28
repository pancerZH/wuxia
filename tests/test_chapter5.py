"""Chapter 5 「临川谢家」: two roads from chapter 4's choice, the 梅花 in the family, the night of the feast."""

import unittest

from wuxia.engine import combat
from wuxia.engine.game import quest_log

from .helpers import make_game, mob, texts
from .test_chapter4 import CH3, LAMP
from .test_encounters import Lucky

CH4 = CH3 + LAMP + ["ch4_lamp_a", "ch4_lamp_b", "ch4_lamp_confessed", "ch4_lamp_judged", "ch4_done"]
STRONG = {k: 200 for k in ("basic_sword", "basic_dodge", "basic_parry", "basic_force", "wuxin_sword", "zhihuan")}


def ch5_game(road: str, **kw):
    """A 云岫 disciple who has finished chapter 4: road "zd" took 明净 to 戒律院 (方丈手书),
    "yx" let him go (枭羽)."""
    item = "abbot_letter" if road == "zd" else "xiao_feather"
    flags = CH4 + ["ch4_lamp_jielv" if road == "zd" else "ch4_lamp_freed"] + kw.pop("flags", [])
    inventory = {item: 1, **kw.pop("inventory", {})}
    return make_game(sect="yunxiu", flags=flags, inventory=inventory, obtained=["token", item], **kw)


def strong(road: str, **kw):
    return ch5_game(road, skills=STRONG, weapon="qingfeng_sword", exp=10 ** 7,
                    enabled={"sword": "wuxin_sword", "parry": "wuxin_sword", "force": "zhihuan"},
                    **{"inventory": {"qingfeng_sword": 1}, **kw})


def win(g, limit=600):
    if g.held:                          # a story fight waits for the first blow
        g.do("动手")
    for _ in range(limit):
        if not g.fighting:
            return
        g.tick()


def fight_out(g, limit=600) -> str:
    """Fight it out; what was said meanwhile."""
    out = texts(g.do("动手")) if g.held else []
    for _ in range(limit):
        if not g.fighting:
            break
        out += texts(g.tick())
    return "".join(out)


class RoadTest(unittest.TestCase):
    def test_the_ship_east_waits_for_chapter_four(self):
        g = make_game(sect="yunxiu", flags=CH3, room="jl_dock")
        self.assertIn("过些日子再开", texts(g.do("南")))
        g = ch5_game("zd", room="jl_dock")
        g.do("南")
        out = texts(g.do("东"))
        self.assertEqual(g.player.room, "lc_dock")
        self.assertIn("梅花", out)
        self.assertIn("xie_guest", g.progress)                  # the letter's road
        self.assertNotIn("owl_lamp", g.progress)

    def test_the_feather_opens_the_painted_boat_and_the_letter_does_not(self):
        g = ch5_game("zd", room="lc_river")
        self.assertNotIn("枭羽", g.topics(mob(g, "shaopo")))
        self.assertIn("不载客", texts(g.do("东")))
        g = ch5_game("yx", room="lc_river")
        g.do("问 摇船婆子 枭羽")
        g.do("东")
        self.assertEqual(g.player.room, "lc_boat")

    def test_the_master_tells_of_his_old_friend(self):
        g = ch5_game("zd", room="main_hall")
        out = texts(g.do("问 顾远山 谢家"))
        self.assertIn("顾远山把旧剑穗交给了你", out)
        self.assertIn("旧时王谢堂前燕", out)
        self.assertNotIn("交给了你", texts(g.do("问 顾远山 谢家")))


class RighteousRoadTest(unittest.TestCase):
    def test_from_the_letter_to_the_confession(self):
        g = ch5_game("zd", room="xie_gate", flags=["event:linchuan"])
        self.assertIn("谢府不见外客", texts(g.do("北")))
        self.assertIn("你把方丈手书交给了门房", texts(g.do("问 门房 拜帖")))
        self.assertNotIn("abbot_letter", g.player.inventory)
        self.assertTrue(g.met("item:abbot_letter"))           # still counts as the letter's road
        g.player.room = "xie_inner"
        self.assertIn("方丈多虑了", texts(g.do("问 老太君 方丈")))
        g.player.room = "xie_hall"
        self.assertIn("两把钥匙", texts(g.do("问 谢守礼 夜枭堂")))
        g.player.room = "xie_inner"
        self.assertIn("梅园里的梅花开得正好", texts(g.do("问 老太君 梅花")))   # no proof yet
        g.player.room = "xie_garden"
        self.assertIn("树洞", texts(g.do("问 花匠 老梅")))
        g.player.room = "xie_inner"
        g.do("问 素娥 信")
        out = texts(g.do("问 老太君 梅花"))
        self.assertIn("夜枭堂的堂主，是老身的大儿子守真", out)
        self.assertIn("「谢府之客」完成", out)
        self.assertIn("feast", g.progress)

    def test_the_seal_on_the_guards_letter_is_the_other_proof(self):
        g = ch5_game("zd", room="xie_hall", flags=["ch5_guest", "ch5_met", "ch5_keys"], inventory={"plum_letter": 1})
        self.assertIn("是母亲的", texts(g.do("问 谢守礼 梅花印信")))
        self.assertIn("ch5_clue_letter", g.player.flags)

    def test_the_family_teaches_only_after_the_feast(self):
        g = ch5_game("zd", room="xie_yard", flags=["ch5_guest"], money=100)
        out = texts(g.do("学 余霞掌 1"))
        self.assertIn("不出谢门", out)
        self.assertNotIn("yuxia_palm", g.player.skills)
        g.do("学 基本拳脚 1")                                     # the coach teaches a guest
        self.assertIn("basic_unarmed", g.player.skills)
        g.player.flags.append("ch5_done")
        g.do("学 余霞掌 1")
        self.assertIn("yuxia_palm", g.player.skills)

    def test_the_barn_guards_fight_and_drop_the_seal(self):
        g = strong("zd", room="lc_farm", flags=["ch5_barn_open"])
        g.do("北")
        self.assertEqual({g.mobs[i].npc.id for i in g.fighting}, {"barn_guard", "barn_chief"})
        win(g)
        g.do("拿 all")
        self.assertIn("plum_letter", g.player.inventory)
        self.assertIn("大觉寺", texts(g.do("问 阿芷 明净")))
        self.assertEqual(g.progress["azhi"], 1)


class OwlRoadTest(unittest.TestCase):
    def test_from_the_boat_to_the_book(self):
        g = strong("yx", room="lc_boat", flags=["event:linchuan", "ch5_boat"])
        self.assertIn("拴住一个人的绳子", texts(g.do("问 霜满天 枭羽")))
        g.player.room = "lc_farm"
        self.assertIn("交给您了", texts(g.do("问 庄头 枭羽")))
        g.do("北")
        self.assertEqual(g.player.room, "lc_barn")
        self.assertFalse(g.fighting)                              # the guards take you for one of theirs
        g.player.room = "lc_lane"
        self.assertIn("推不开", texts(g.do("北")))
        g.player.room = "lc_boat"
        self.assertIn("燕归旧堂", texts(g.do("问 霜满天 口信")))
        g.player.room = "lc_lane"
        self.assertIn("什么人", texts(g.do("北")))                   # the night watch
        win(g)
        g.do("西")
        self.assertEqual(g.player.room, "xie_inner")
        self.assertIn("老身就是夜枭堂说的『梅花』", texts(g.do("问 老太君 口信")))
        g.player.room = "lc_boat"
        out = texts(g.do("问 霜满天 复命"))
        self.assertIn("霜满天把堂前燕抄本交给了你", out)
        self.assertIn("「画舫之灯」完成", out)
        self.assertNotIn("smt_boat", [m.npc.id for m in g.mobs_here()])   # off to the shrine

    def test_the_sister_goes_free_once_her_brother_is_found(self):
        g = ch5_game("yx", room="lc_barn", flags=["ch5_owl_accepted", "ch5_barn_open", "ch5_guard"])
        self.assertIn("他在哪儿", texts(g.do("问 阿芷 明净")))
        g.player.room = "lc_road"
        g.do("问 明净 阿芷")
        g.player.room = "lc_barn"
        self.assertIn("兄妹俩抱在一起", texts(g.do("问 阿芷 明净")))
        self.assertTrue(g.met("ch5_azhi_free"))


class FeastTest(unittest.TestCase):
    def test_the_righteous_road_brings_help(self):
        for flags, stacks in (([], 5), (["ch4_healed"], 6)):
            with self.subTest(flags=flags):
                g = ch5_game("zd", room="xie_inner", flags=["ch5_feast"] + flags)
                out = texts(g.do("北"))
                self.assertIn("谢守义带着护院", out)
                self.assertEqual([g.mobs[i].npc.id for i in g.fighting], ["smt"])     # no minions
                self.assertEqual(mob(g, "smt").effects["siege"][0], stacks)

    def test_the_owl_road_fights_alone_against_three(self):
        g = ch5_game("yx", room="xie_inner", flags=["ch5_feast"])
        out = texts(g.do("北"))
        self.assertIn("假灯", out)
        self.assertEqual([g.mobs[i].npc.id for i in g.fighting], ["smt", "shrine_minion_a", "shrine_minion_b"])
        self.assertNotIn("siege", mob(g, "smt").effects)
        g.do("动手")
        out = texts(g.do("杀 shrine_minion_b"))                 # turn on one of the others
        self.assertIn("转身攻向", out)
        self.assertEqual(g.mobs[g.fighting[0]].npc.id, "shrine_minion_b")

    def test_the_hall_master_withdraws_at_half_health(self):
        g = strong("zd", room="xie_shrine", flags=["ch5_feast", "kill:smt"], inventory={"old_tassel": 1})
        self.assertIn("这有什么错", texts(g.do("问 夜泊先生 谢守真")))
        out = texts(g.do("杀 夜泊先生"))
        self.assertIn("这是……顾远山", out)
        yebo = mob(g, "yebo")
        self.assertEqual(yebo.effects["distracted"][0], 2)
        yebo.hp = yebo.max_hp // 2 + 1
        out = ""
        for _ in range(60):
            out += texts(g.tick())
            if not g.fighting:
                break
        self.assertIn("娘，守真走了", out)
        self.assertNotIn("扑通一声倒在地上", out)                  # he leaves, he is not killed
        self.assertTrue(g.met("kill:yebo"))
        self.assertGreater(yebo.hp, 0)
        self.assertNotIn("yebo", [m.npc.id for m in g.mobs_here()])

    def test_the_two_endings(self):
        for reply, item, flag in ((1, "xie_token", "ch5_told"), (2, "shouzhen_letter", "ch5_kept")):
            with self.subTest(reply=reply):
                g = ch5_game("zd", room="xie_inner", flags=["ch5_feast", "kill:smt", "kill:yebo"])
                g.do("问 老太君 守真")
                out = texts(g.do(f"答 {reply}"))
                self.assertIn("【第五章 · 临川谢家 完】", out)
                self.assertIn(item, g.player.inventory)
                self.assertTrue(g.met(flag) and g.met("ch5_done"))
                self.assertTrue(any("梅花宴】已完成" in line and "（未完待续）" in line for line in quest_log(g)))

    def test_what_the_family_head_knows(self):
        cases = (("zd", "ch5_told", "母亲的事"), ("zd", "ch5_kept", "祠堂那夜的事"),
                 ("yx", "ch5_kept", "你是何人"))
        for road, flag, line in cases:
            with self.subTest(road=road, flag=flag):
                flags = ["ch5_feast", "kill:smt", "kill:yebo", "ch5_done", flag] + (["ch5_guest"] if road == "zd" else [])
                g = ch5_game(road, room="xie_hall", flags=flags)
                said = {texts(g.do("聊 谢守礼")) for _ in range(30)}
                self.assertTrue(all(line in x for x in said), said)

    def test_telling_the_family_makes_the_owl_a_guest(self):
        g = ch5_game("yx", room="xie_inner", flags=["ch5_feast", "kill:smt", "kill:yebo", "ch5_owl_task"], money=100)
        g.do("问 老太君 守真")
        self.assertIn("大门，给你开着", texts(g.do("答 1")))
        g.player.room = "xie_gate"
        g.do("北")
        self.assertEqual(g.player.room, "xie_hall")              # in by the front door
        self.assertNotIn("你是何人", texts(g.do("聊 谢守礼")))
        g.do("东")
        g.do("学 余霞掌 1")                                       # 谢守义 teaches the family's guest
        self.assertIn("yuxia_palm", g.player.skills)
        self.assertIn("谢家传艺", "".join(quest_log(g)))

    def test_the_iron_casket(self):
        g = ch5_game("zd", room="xie_hall", flags=["ch5_guest", "ch5_done", "ch5_told"])
        self.assertIn("祠堂铁匣", "".join(quest_log(g)))
        out = texts(g.do("问 谢守礼 铁匣"))
        self.assertIn("守真若归，祠堂的门，不必再锁", out)
        self.assertIn("「祠堂铁匣」完成", out)
        self.assertIn("不锁了", texts(g.do("问 谢守礼 铁匣")))
        self.assertIn("重新写进族谱", texts(g.do("问 谢守礼 大哥")))

    def test_the_letter_goes_home_to_the_master(self):
        g = ch5_game("zd", room="main_hall", flags=["ch5_done", "ch5_kept", "kill:yebo"],
                     inventory={"shouzhen_letter": 1, "old_tassel": 1, "abbot_letter": 1})
        self.assertIn("守真的信", "".join(quest_log(g)))
        out = texts(g.do("问 顾远山 谢家"))
        self.assertIn("他还活着", out)
        self.assertIn("「守真的信」完成", out)
        self.assertIn("shouzhen_letter", g.player.inventory)       # he gives it back
        told = ch5_game("zd", room="main_hall", flags=["ch5_done", "ch5_told", "kill:yebo"],
                        inventory={"old_tassel": 1, "abbot_letter": 1})
        self.assertIn("他还记得我", texts(told.do("问 顾远山 谢家")))

    def test_the_boat_hold_after_the_feast(self):
        g = ch5_game("yx", room="lc_boat", flags=["ch5_boat", "ch5_feast"])
        self.assertNotIn("lc_hold", g.exits().values())
        g.player.flags += ["kill:smt", "kill:yebo"]
        g.do("下")
        out = texts(g.do("拿 夜泊身法图谱"))
        self.assertIn("「人去舟空」完成", out)
        self.assertIn("yebo_book", g.player.inventory)


class SneakTest(unittest.TestCase):
    """夜探谢府: on the owl road the back gate leads into a house that does not know you."""

    def test_the_night_watch_meets_only_the_intruder(self):
        g = strong("yx", room="lc_lane", flags=["ch5_owl_task"])
        out = texts(g.do("北"))
        self.assertIn("什么人", out)
        self.assertEqual([g.mobs[i].npc.id for i in g.fighting], ["xie_patrol", "xie_patrol"])
        self.assertIn("up", g.exits())
        self.assertIn("晕了过去", fight_out(g))                       # knocked out, not killed
        guest = strong("zd", room="xie_garden", flags=["ch5_guest", "ch5_met", "ch5_keys"])
        self.assertNotIn("xie_patrol", [m.npc.id for m in guest.mobs_here()])
        self.assertNotIn("up", guest.exits())
        self.assertIn("不给外人看", texts(guest.do("北")))
        told = strong("yx", room="xie_garden", flags=["ch5_owl_task", "ch5_told"])
        self.assertNotIn("xie_patrol", [m.npc.id for m in told.mobs_here()])   # 谢家 knows you now

    def test_the_patrols_carry_the_spring_grass_manual(self):
        g = strong("yx", room="lc_lane", flags=["ch5_owl_task"])
        g.rng = Lucky()
        g.do("北")
        self.assertEqual(fight_out(g).count("掉出了春草掌谱"), 1)       # two patrols, one copy

    def test_watching_from_the_roof(self):
        g = strong("yx", room="xie_garden", flags=["ch5_owl_task"])
        g.rng = Lucky()
        self.assertIn("偷看谢家练功", texts(g.do("上")))
        win(g)
        g.do("打坐")
        out = texts(g.tick())
        self.assertIn("【偷学】", out)
        self.assertIn("yuxia_notes", g.player.inventory)
        self.assertEqual(g.world.items["yuxia_notes"].cap, 60)

    def test_the_keeper_of_the_library(self):
        g = strong("yx", room="xie_garden", flags=["ch5_owl_task", "kill:xie_patrol"])
        for m in g.mobs_here():
            m.alive = m.npc.id != "xie_patrol"
        g.rng = Lucky()
        out = texts(g.do("北"))
        self.assertIn("你是第二个", out)
        self.assertNotIn("族谱", out)                  # no time to look around in a fight
        out = fight_out(g)
        self.assertLess(out.index("掉出了东山心法残卷"), out.index("长子守真"))   # once he is down
        g.do("拿 all")
        self.assertIn("dongshan_scroll", g.player.inventory)
        self.assertEqual(g.world.items["dongshan_scroll"].cap, 50)

    def test_the_genealogy_waits_for_a_win(self):
        g = ch5_game("yx", room="xie_garden", flags=["ch5_owl_task"])    # too weak for him
        for m in g.mobs_here():
            m.alive = m.npc.id != "xie_patrol"
        g.do("北")
        self.assertTrue(g.fighting)
        for _ in range(600):
            if not g.fighting and g.player.room != "xie_library":
                break
            g.tick()
        self.assertNotEqual(g.player.room, "xie_library")              # knocked out
        self.assertNotIn("event:wuyi_genealogy", g.player.flags)


class PoemTest(unittest.TestCase):
    def test_three_lines_for_a_palm_manual(self):
        g = ch5_game("yx", room="lc_tea")
        self.assertIn("池塘生春草", texts(g.do("问 谢絮 接诗")))
        self.assertIn("薛道衡", texts(g.do("答 空梁落燕泥")))      # wrong: ask again
        self.assertNotIn("ch5_poem1", g.player.flags)
        g.do("问 谢絮 接诗")
        g.do("答 园柳变鸣禽")
        self.assertIn("余霞散成绮", texts(g.do("问 谢絮 接诗")))
        g.do("答 澄江静如练")
        g.do("问 谢絮 接诗")
        out = texts(g.do("答 柳絮"))
        self.assertIn("谢絮把春草掌谱交给了你", out)
        self.assertIn("「听雨楼接诗」完成", out)


class CombatTest(unittest.TestCase):
    def test_the_attack_target_can_be_switched(self):
        g = ch5_game("yx", room="xie_inner", flags=["ch5_feast"])
        g.do("北")
        self.assertIn("看招", texts(g.do("杀 霜满天")))                # the first blow starts it
        self.assertIn("已经在和霜满天交手了", texts(g.do("杀 霜满天")))
        g.do("杀 shrine_minion_a")
        g.do("杀 霜满天")
        self.assertEqual(g.mobs[g.fighting[0]].npc.id, "smt")

    def test_a_flee_share_out_of_range_is_reported(self):
        from wuxia.engine.loader import check_world
        from .helpers import WORLD
        WORLD.npcs["yebo"].flee_at = 1.0
        try:
            self.assertIn("npc yebo: flee_at must be in [0, 1)", check_world(WORLD))
        finally:
            WORLD.npcs["yebo"].flee_at = 0.5

    def test_a_boss_met_once_drops_for_certain(self):
        from wuxia.engine.loader import check_world
        from .helpers import WORLD
        smt = WORLD.npcs["smt"]
        self.assertEqual(smt.loot, [("shuangwen_armor", 1.0)])
        smt.loot = [("shuangwen_armor", 0.08)]
        try:
            self.assertIn("npc smt: appears once, so its loot must be certain", check_world(WORLD))
        finally:
            smt.loot = [("shuangwen_armor", 1.0)]


if __name__ == "__main__":
    unittest.main()
