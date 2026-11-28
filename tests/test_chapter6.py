"""Chapter 6 「夜半钟声」, the last: 枫桥, the letters that never arrived, the bell at midnight."""

import unittest

from wuxia.engine.game import quest_log

from .helpers import WORLD, make_game, mob, texts
from .test_chapter5 import CH4, STRONG, ch5_game, fight_out, win

CH5 = CH4 + ["event:linchuan", "ch5_feast", "kill:smt", "kill:yebo", "ch5_done"]


def ch6(road: str = "zd", **kw):
    """A strong 云岫 disciple who has finished chapter 5: on the righteous road ("zd") or the owl's."""
    flags = CH5 + (["ch5_guest"] if road == "zd" else []) + kw.pop("flags", [])
    inventory = {"old_tassel": 1, "qingfeng_sword": 1, **kw.pop("inventory", {})}
    return ch5_game(road, flags=flags, inventory=inventory, skills={**STRONG, **kw.pop("skills", {})},
                    weapon="qingfeng_sword", exp=10 ** 7,
                    enabled={"sword": "wuxin_sword", "parry": "wuxin_sword", "force": "zhihuan"}, **kw)


class RoadTest(unittest.TestCase):
    def test_the_night_boat_sails_once_chapter_five_is_done(self):
        g = make_game(room="lc_dock", flags=CH4 + ["event:linchuan"])
        self.assertIn("不开船", texts(g.do("东南")))
        g = ch6(room="lc_dock")
        g.do("东南")
        self.assertEqual(g.player.room, "lc_nightboat")
        out = texts(g.do("东"))
        self.assertIn("钟响", out)
        self.assertIn("夜半钟声", "".join(quest_log(g)))

    def test_the_boatwoman_saw_the_letters_go_by(self):
        g = ch6(room="lc_river")
        self.assertIn("钟老板转的", texts(g.do("问 摇船婆子 信")))
        self.assertIn("枫桥", texts(g.do("问 摇船婆子 夜航船")))


class StoryTest(unittest.TestCase):
    def test_from_the_ship_office_to_the_truth(self):
        g = ch6(room="fq_shop", flags=["event:fengqiao"], inventory={"yexiao_letter": 1})
        self.assertIn("寒钟寺", texts(g.do("问 钟老板 谢守真")))
        self.assertIn("外人进不得", texts(g.do("东")))
        g.player.room = "hz_hall"
        self.assertNotIn("down", g.exits("hz_tower"))
        self.assertIn("不是给外人看的", texts(g.do("北")))          # the bell keepers
        win(g)
        g.do("下")
        self.assertEqual(g.player.room, "hz_vault")
        self.assertIn("燕子就要飞出去了", texts(g.do("问 谢守真 经阁")))
        self.assertIn("从来不画夜枭", texts(g.do("问 谢守真 密信")))
        self.assertIn("一封也没有了", texts(g.do("问 谢守真 顾远山")))
        self.assertNotIn("down", texts(g.do("问 谢守真 信")))         # nothing to show yet
        self.assertNotIn("ch6_truth", g.player.flags)
        g.player.room = "fq_shop"
        self.assertNotIn("zhong_shop", [m.npc.id for m in g.mobs_here()])   # off to the temple
        self.assertIn("送米", texts(g.do("聊 船行伙计")))
        g.do("东")
        out = fight_out(g)
        self.assertIn("谢守真亲启", out)                              # what the cabinet held
        self.assertIn("old_letters", g.player.inventory)
        self.assertIn("cargo_book", g.player.inventory)
        g.player.room = "hz_vault"
        out = texts(g.do("问 谢守真 信"))
        self.assertIn("钟晚舟", out)
        self.assertIn("是顾远山", out)
        self.assertIn("guyuan_fq", [m.npc.id for m in g.mobs_here()])
        out = texts(g.do("问 谢守真 顾远山"))
        self.assertIn("我一封也没收到", out)
        self.assertIn("你把旧剑穗交给了谢守真", out)
        self.assertIn("一下子就到了 80 级", out)
        self.assertIn("【境界】你的「燕归云」到了 80 级", out)
        self.assertEqual(g.player.skills["yanguiyun"], 80)
        self.assertNotIn("old_tassel", g.player.inventory)

    def test_without_the_tassel_the_master_brings_it(self):
        g = ch6(room="hz_vault", flags=["event:fengqiao", "ch6_met", "ch6_truth"])
        del g.player.inventory["old_tassel"]
        out = texts(g.do("问 谢守真 顾远山"))
        self.assertIn("顾远山从剑柄上解下一条旧剑穗", out)
        self.assertEqual(g.player.skills["yanguiyun"], 80)

    def test_his_family_has_word_for_him(self):
        for flag, topic, line in (("ch5_kept", "娘", "娘不怪他"), ("ch5_casket", "祠堂", "不必再锁")):
            with self.subTest(topic=topic):
                g = ch6(room="hz_vault", flags=["ch6_met", "ch6_truth", flag])
                self.assertIn(line, texts(g.do(f"问 谢守真 {topic}")))
                self.assertIn("ch6_family", g.player.flags)

    def test_the_master_leaves_yunxiu_while_in_fengqiao(self):
        g = ch6(room="main_hall", flags=["ch6_met"])
        self.assertIn("master", [m.npc.id for m in g.mobs_here()])
        g.player.flags.append("ch6_truth")
        self.assertNotIn("master", [m.npc.id for m in g.mobs_here()])
        g.player.flags.append("ch6_done")
        self.assertIn("master", [m.npc.id for m in g.mobs_here()])

    def test_the_owl_ledger_exposes_zhong_in_shop_and_bell_tower(self):
        g = ch6("yx", room="fq_shop", flags=["event:fengqiao"], inventory={"owl_ledger": 1})
        out = texts(g.do("问 钟老板 账册"))
        self.assertIn("寒钟寺", out)
        self.assertIn("ch6_lead", g.player.flags)
        g = ch6("yx", room="hz_hall", flags=BellTowerTest.ARRIVED, inventory={"owl_ledger": 1})
        out = texts(g.do("北"))
        self.assertIn("倒卖秘籍", out)
        self.assertEqual(mob(g, "sizhong").effects["distracted"][0], 3)


class BellTowerTest(unittest.TestCase):
    ARRIVED = ["event:fengqiao", "ch6_met", "ch6_truth", "ch6_art", "kill:hz_bellguard_a", "kill:hz_bellguard_b"]

    def test_every_friend_made_comes_to_the_bell_tower(self):
        cases = (("zd", ["ch3_duel_done", "ch4_healed"], {"xie_token": 1}, ["秦照", "楚原", "大觉寺武僧", "谢守义"], 6),
                 ("yx", ["ch4_lamp_freed", "ch5_azhi_free"], {}, ["明净带着阿芷"], 2),
                 ("zd", [], {}, ["大觉寺武僧"], 3))
        for road, flags, inv, friends, siege in cases:
            with self.subTest(road=road, flags=flags):
                g = ch6(road, room="hz_hall", flags=self.ARRIVED + flags, inventory=inv)
                out = texts(g.do("北"))
                self.assertIn("顾远山长剑出鞘", out)
                self.assertIn("你的钟声，今夜不灵了", out)
                for friend in friends:
                    self.assertIn(friend, out)
                boss = mob(g, "sizhong")
                self.assertEqual(boss.effects["siege"][0], siege)
                self.assertEqual(boss.effects["distracted"][0], 2)
                self.assertEqual({g.mobs[i].npc.id for i in g.fighting}, {"sizhong", "sz_man_a", "sz_man_b"})

    def test_the_boss_drops_the_seven_star_sword(self):
        g = ch6(room="hz_hall", flags=self.ARRIVED)
        g.do("北")
        for i in g.fighting:                                          # the fight itself is balanced elsewhere
            g.mobs[i].hp = 30
        out = fight_out(g)
        self.assertIn("有什么错", out)                                # his last words
        g.do("拿 all")
        self.assertIn("qixing_sword", g.player.inventory)


class EndingTest(unittest.TestCase):
    def test_the_three_endings(self):
        cases = ((1, "ch6_return", "jianghu_tie", False), (2, "ch6_spread", "xisui_dan", True),
                 (3, "ch6_burn", None, False))
        for reply, flag, item, stays in cases:
            with self.subTest(reply=reply):
                g = ch6(room="hz_vault", flags=BellTowerTest.ARRIVED + ["kill:sizhong"], skills={"yanguiyun": 80})
                g.do("问 谢守真 经阁")
                out = texts(g.do(f"答 {reply}"))
                self.assertIn("【终章 · 夜半钟声 完】", out)
                self.assertTrue(g.met(flag) and g.met("ch6_done"))
                if item:
                    self.assertIn(item, g.player.inventory)
                else:
                    self.assertEqual(g.player.skills["yanguiyun"], 85)   # burnt: only what is in your head
                self.assertEqual("shouzhen" in [m.npc.id for m in g.mobs_here()], stays)
                self.assertNotIn("guyuan_fq", [m.npc.id for m in g.mobs_here()])
                self.assertTrue(any("夜半钟声】已完成" in line and "（全书完）" in line for line in quest_log(g)))

    def test_the_fishermans_son_goes_home(self):
        g = ch6(room="fq_bridge", flags=["event:fengqiao"])
        self.assertIn("阿水", texts(g.do("问 老渔翁 渔火")))
        g.player.room = "hz_vault"
        g.player.flags += ["ch6_met"]
        self.assertIn("我想把这部拳谱抄完", texts(g.do("问 阿水 爹")))
        g.player.flags += ["kill:sizhong"]
        self.assertNotIn("ashui", [m.npc.id for m in g.mobs_here()])
        g.player.room = "fq_bridge"
        out = texts(g.do("问 老渔翁 渔火"))
        self.assertIn("阿水回来了", out)
        self.assertIn("「渔火」完成", out)


class ArtTest(unittest.TestCase):
    def test_the_art_is_a_palm_bare_handed_and_a_sword_with_a_sword(self):
        sword = {mv.name for mv in WORLD.skills["yanguiyun"].moves if mv.type == "sword"}
        palm = {mv.name for mv in WORLD.skills["yanguiyun"].moves if mv.type == "unarmed"}
        for weapon, names in (("qingfeng_sword", sword), ("", palm)):
            with self.subTest(weapon=weapon or "bare hands"):
                g = make_game(room="wild_road", skills={"yanguiyun": 80, "basic_sword": 80, "basic_unarmed": 80},
                              enabled={"sword": "yanguiyun", "unarmed": "yanguiyun"}, weapon=weapon,
                              inventory={"qingfeng_sword": 1} if weapon else {})
                g.do("西")                                            # wolves
                out = fight_out(g)
                used = {n for n in sword | palm if f"「{n}」" in out}
                self.assertTrue(used and used <= names, used)

    def test_a_grant_never_lowers_an_art(self):
        g = ch6(room="hz_vault", flags=["ch6_met", "ch6_truth"], skills={"yanguiyun": 90})
        g.do("问 谢守真 顾远山")
        self.assertEqual(g.player.skills["yanguiyun"], 90)

    def test_a_move_for_a_type_the_art_lacks_is_reported(self):
        from wuxia.engine.loader import check_world
        mv = WORLD.skills["yanguiyun"].moves[0]
        mv.type = "blade"
        try:
            self.assertTrue(any("is for 'blade'" in x for x in check_world(WORLD)))
        finally:
            mv.type = "sword"


if __name__ == "__main__":
    unittest.main()
