"""Finale 「霜降问罪 · 兵部密院」 of 《断符行》: allies, 绝世双绝, 韩牧之, and all 4 endings."""

import unittest

from wuxia.engine.game import quest_log

from .helpers import mob, texts
from .test_chapter5 import fight_out
from .test_duanfu_ch3 import CH2_FLAGS
from .test_duanfu_p0 import DUANFU, duanfu_game

CH3_FLAGS = CH2_FLAGS + [
    "event:ch3_arrived", "ch3_arrived", "ch3_chamber_open",
    "kill:tuobalie", "ch3_got_right_tally", "kill:weiwujiu",
    "ch3_escaped_market", "ch3_done",
]


def ch4_game(sect: str = "heisha", room: str = "bj_inn", **kw):
    flags = CH3_FLAGS + (["event:ch4_arrived", "ch4_arrived"] if room != "cz_road" else []) + kw.pop("flags", [])
    inventory = {
        "left_tally": 1, "right_tally": 1, "treaty_copy": 1, "bailang_letter": 1,
        **kw.pop("inventory", {}),
    }
    return duanfu_game(room=room, sect=sect, flags=flags, inventory=inventory, **kw)


def endgame_hero(sect: str = "heisha", room: str = "bj_inner_hall", **kw):
    defaults = dict(
        flags=["ch4_allies_ready"],
        inventory={"xuanyuan_gloves": 1, "jinsi_armor": 1, "jiuxiao_dan": 5},
        weapon="xuanyuan_gloves", armor="jinsi_armor",
        attrs={"str": 50, "con": 50, "dex": 48, "int": 36},
        skills={
            "basic_unarmed": 115, "zhaohanqing": 110, "basic_dodge": 108,
            "talang_step": 105, "basic_parry": 112, "basic_force": 115, "shanhe_force": 110,
        },
        enabled={
            "unarmed": "zhaohanqing", "parry": "zhaohanqing",
            "dodge": "talang_step", "force": "shanhe_force",
        },
        exp=260000, pot=15000,
    )
    defaults.update(kw)
    return ch4_game(sect=sect, room=room, **defaults)


class CapitalRelocationAndShrineTest(unittest.TestCase):
    def test_allies_relocate_to_capital_and_grant_allies_and_secret_tunnel(self):
        g = duanfu_game(room="cz_heisha", sect="heisha", flags=CH3_FLAGS + ["saved_medic"])
        self.assertIn("huajiuniang_cz", [m.npc.id for m in g.mobs_here()])
        g.player.room = "cz_road"
        g.do("东")
        self.assertEqual(g.player.room, "bj_road")
        out = texts(g.do("东"))
        self.assertEqual(g.player.room, "bj_south_gate")
        self.assertIn("兵部密院", out)
        self.assertTrue(g.met("ch4_arrived"))
        # Chenzhou masters & medic relocated cleanly to bj_inn
        for old_room, old_id in [
            ("cz_jingan", "xiaolie_cz"),
            ("cz_taiyue", "suchenzhou_cz"),
            ("cz_heisha", "huajiuniang_cz"),
            ("cz_reed_boat", "shen_medic"),
        ]:
            g.player.room = old_room
            self.assertNotIn(old_id, [m.npc.id for m in g.mobs_here()])
        g.player.room = "bj_inn"
        here = {m.npc.id for m in g.mobs_here()}
        self.assertTrue({"xiaolie_bj", "suchenzhou_bj", "huajiuniang_bj", "shen_medic_bj"} <= here)
        # Learning shared basic skill in bj_inn picks player's own sect master (花九娘), not 萧烈!
        g.player.exp, g.player.pot = 200000, 500
        out = texts(g.do("学 基本拳脚 1"))
        self.assertIn("向花九娘请教", out)
        self.assertNotIn("萧烈", out)
        # With high favor on 萧/苏/花 -> allies == 3 and 花九娘 opens secret tunnel
        g.player.vars.update({"favor_xiao": 2, "favor_su": 2, "favor_hua": 2})
        g.do("问 萧烈 会盟")
        g.do("问 苏沉舟 会盟")
        g.do("问 花九娘 会盟")
        self.assertEqual(g.player.vars["allies"], 3)
        self.assertTrue(g.met("ch4_secret_tunnel"))
        self.assertTrue(g.met("ch4_allies_ready"))
        # Secret drain bypasses front gate straight to bj_garden
        g.player.room = "bj_alley_hub"
        self.assertIn("west", g.exits())
        g.do("西")
        self.assertEqual(g.player.room, "bj_secret_drain")
        g.do("北")
        self.assertEqual(g.player.room, "bj_garden")

    def test_shrine_grants_both_peerless_arts_and_universal_enable(self):
        g = ch4_game("heisha", room="bj_shrine", exp=150000, pot=5000)
        out1 = texts(g.do("调查 北疆忠魂碑"))
        out2 = texts(g.do("调查 合符供案"))
        self.assertIn("照汗青", out1)
        self.assertIn("山河无尽藏", out2)
        self.assertIn("zhaohanqing_manual", g.player.inventory)
        self.assertIn("shanhe_manual", g.player.inventory)
        g.do("读 《照汗青》残卷")
        g.do("读 《山河无尽藏》总纲")
        self.assertIn("zhaohanqing", g.player.skills)
        self.assertIn("shanhe_force", g.player.skills)
        # 照汗青 can be enabled on unarmed, blade, sword, staff, and parry!
        for t in ("unarmed", "blade", "sword", "staff", "parry"):
            self.assertIn(t, DUANFU.skills["zhaohanqing"].types)
        g.do("激发 拳脚 照汗青")
        self.assertEqual(g.player.enabled["unarmed"], "zhaohanqing")


class MinistryInfiltrationTest(unittest.TestCase):
    def test_yanke_final_battle_archive_solstice_order_and_shadow_guards(self):
        g = endgame_hero(
            "heisha", room="bj_outer_court",
            flags=["ch4_allies_ready", "ally_su"],
            inventory={"xuanyuan_gloves": 1, "jinsi_armor": 1, "true_draft": 1},
        )
        # 严恪 triggers true_draft weakness
        g.player.room = "bj_garden"
        out = texts(g.do("东"))
        self.assertIn("真笔迹底稿", out)
        self.assertEqual(mob(g, "yanke_bj").effects["distracted"][0], 2)
        g.do("动手")
        fight_out(g)
        self.assertTrue(g.met("kill:yanke_bj"))
        # Archive: defeat guard and take 冬至断援密令
        g.do("东")
        self.assertEqual(g.player.room, "bj_archive")
        self.assertIn("死死守在铁柜前", texts(g.do("调查 冬至绝密案卷")))
        g.do("杀 档库死士")
        fight_out(g)
        self.assertIn("冬至断援密令", texts(g.do("调查 冬至绝密案卷")))
        self.assertIn("solstice_order", g.player.inventory)
        # Hallway: 苏沉舟 ally weakness weakens 金牌暗卫统领
        g.do("西")
        out = texts(g.do("北"))
        self.assertIn("苏沉舟率剑宗清流", out)
        self.assertEqual(mob(g, "bj_shadow_a").effects["distracted"][0], 2)
        g.do("动手")
        fight_out(g)


class FourEndingsTest(unittest.TestCase):
    def test_ending_1_defy_han_imperial_lockdown_and_dengwen_drum(self):
        # True ending NOT unlocked (allies < 2, no saved_medic) -> 3 replies: 1 = Defy (Ending 1)
        g = endgame_hero("heisha", room="bj_inner_hall", vars={"chivalry": 4, "heat": 4})
        g.do("问 韩牧之 问罪")
        self.assertEqual(len(g.replies()), 3)
        out = texts(g.do("答 1"))
        self.assertIn("警钟", out)
        self.assertTrue(g.met("ch4_defied_han"))
        g.do("杀 韩牧之")
        out = fight_out(g)
        self.assertIn("马蹄声", out)
        self.assertTrue(g.met("ch4_alarm_breakout"))
        self.assertFalse(g.met("ch4_done"))
        # Must break through the 3v1 Imperial Guard lockdown at bj_alley_hub!
        g.player.hp, g.player.neili = g.player.max_hp, g.player.max_neili
        g.player.room = "bj_ministry_gate"
        out = texts(g.do("南"))
        self.assertEqual(g.player.room, "bj_alley_hub")
        self.assertIn("铁骁", out)
        self.assertEqual(len(g.fighting), 3)
        g.do("动手")
        out = fight_out(g)
        self.assertIn("天策玄金护手", out)
        self.assertTrue(g.met("ch4_broke_imperial"))
        g.do("拿 天策玄金护手")
        self.assertIn("你戴上了天策玄金护手", texts(g.do("装备 天策玄金护手")))
        # Ring 登闻鼓 at bj_drum_square -> Ending 1!
        g.do("南")
        g.do("东")
        self.assertEqual(g.player.room, "bj_drum_square")
        out = texts(g.do("调查 登闻鼓"))
        self.assertIn("结局一 · 血诏昭雪", out)
        self.assertTrue(g.met("ending_blood"))
        self.assertTrue(g.met("ch4_done"))
        self.assertTrue(any("霜降问罪】已完成" in line for line in quest_log(g)))

    def test_ending_2_blade_and_ending_3_seal_and_direct_brawl(self):
        # Ending 2: 孤刃沉沙
        g = endgame_hero("taiyue", room="bj_inner_hall")
        g.do("问 韩牧之 问罪")
        g.do("答 2")
        g.do("杀 韩牧之")
        out = fight_out(g)
        self.assertIn("孤刃沉沙", out)
        self.assertTrue(g.met("ending_blade"))
        self.assertTrue(g.met("ch4_done"))

        # Ending 3: 封符守局
        g = endgame_hero("jingan", room="bj_inner_hall")
        g.do("问 韩牧之 问罪")
        g.do("答 3")
        g.do("杀 韩牧之")
        out = fight_out(g)
        self.assertIn("封符守局", out)
        self.assertTrue(g.met("ending_seal"))
        self.assertTrue(g.met("ch4_done"))

        # Attacking 韩牧之 directly without replying never softlocks
        g = endgame_hero("heisha", room="bj_inner_hall")
        g.do("杀 韩牧之")
        fight_out(g)
        self.assertTrue(g.met("ending_blade"))
        self.assertTrue(g.met("ch4_done"))

    def test_ending_4_hidden_true_ending_with_allies_and_witness(self):
        g = endgame_hero(
            "heisha", room="bj_inner_hall",
            flags=["ch4_allies_ready", "ally_xiao", "ally_su", "ally_hua", "saved_medic"],
            vars={"chivalry": 8, "heat": 4, "allies": 3},
            inventory={"xuanyuan_gloves": 1, "jinsi_armor": 1, "solstice_order": 1},
        )
        g.do("问 韩牧之 问罪")
        # True ending option unlocked as reply 1 (4 replies total)!
        self.assertEqual(len(g.replies()), 4)
        self.assertIn("不用你的脏买卖", g.replies()[0].label)
        g.do("答 1")
        self.assertTrue(g.met("ch4_choice_true"))
        # All 4 ally/evidence weaknesses fire on 韩牧之!
        out = texts(g.do("杀 韩牧之"))
        self.assertIn("御史台铁面弹劾", out)
        self.assertIn("太岳清流", out)
        self.assertIn("沈青崖", out)
        self.assertIn("冬至断援密令", out)
        self.assertEqual(mob(g, "hanmuzhi").effects["distracted"][0], 3)
        self.assertEqual(mob(g, "hanmuzhi").effects["flaw"][0], 2)
        out = fight_out(g)
        self.assertTrue(g.met("ch4_true_ready"))
        # Ring 登闻鼓 -> Hidden True Ending!
        g.player.room = "bj_drum_square"
        out = texts(g.do("调查 登闻鼓"))
        self.assertIn("隐藏真结局 · 天下无孤城", out)
        self.assertTrue(g.met("ending_true"))
        self.assertTrue(g.met("ch4_done"))
        # Verify zero Finale combat NPCs enable a healing force
        for nid in ("bj_iron_guard", "bj_gate_captain", "bj_gate_soldier", "yanke_bj",
                    "bj_archive_guard", "bj_shadow_a", "bj_shadow_b", "hanmuzhi",
                    "bj_imperial_commander", "bj_imperial_elite", "bj_imperial_guard"):
            self.assertNotIn("force", DUANFU.npcs[nid].enabled)


if __name__ == "__main__":
    unittest.main()
