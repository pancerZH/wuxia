"""Chapter 2 「江南旧影」 and Chapter 3 「血路商道」 of 《千山覆雪》 (wuxia/worlds/fuxue)."""

import random
import unittest

from wuxia.engine import Game, load_world, new_player
from wuxia.engine.skills import neili_cap, refresh

from .helpers import texts
from .test_chapter5 import fight_out

FUXUE = load_world("fuxue")


def play_fight(g: Game, art: str = "") -> str:
    """Fight like a real player: open with 动手, use the enabled perform when ready, eat a pill if low."""
    out = ""
    if g.held:
        out += texts(g.do("动手"))
    for _ in range(120):
        if not g.fighting:
            break
        p = g.player
        if p.hp < p.max_hp * 0.45:
            for pill in ("baidu_pill", "jiuzhuan_dan", "jinchuang"):
                if p.inventory.get(pill):
                    out += texts(g.do(f"eat {pill}"))
                    break
        if art and not p.cooldowns.get(art) and p.neili >= FUXUE.skills[art].perform.cost:
            out += texts(g.do(f"perform {art}"))
        out += texts(g.tick())
    return out


def ch2_game(room: str = "ch2_suzhou_road", sect: str = "qixia", **kw) -> Game:
    attrs = kw.pop("attrs", {"str": 20, "con": 20, "dex": 20, "int": 20})
    p = new_player(FUXUE, "沈客", attrs)
    p.room = room
    p.sect = sect
    p.exp = kw.pop("exp", 320000)
    p.pot = kw.pop("pot", 600)
    p.money = kw.pop("money", 400)
    p.flags = kw.pop("flags", [
        "p0_helped_meng", "p0_temple_done", "p0_heard_sects", "p0_done",
        "ch1_winter", "ch1_exam_done", "qx_exam_passed", "zh_exam_passed", "cm_exam_passed",
        "ch1_prisoners_freed", "ch1_done", "ch2_spring",
    ])
    p.vars = kw.pop("vars", {"merit": 18, "renown": 12, "alignment": 6})
    default_skills = {
        "qixia": {"basic_sword": 58, "shuanglin_sword": 58, "basic_force": 58, "suxia_force": 56,
                  "basic_dodge": 56, "lingyan_step": 56, "basic_parry": 56},
        "zhenhe": {"basic_blade": 58, "pilang_blade": 58, "basic_staff": 58, "suojiang_staff": 56,
                   "basic_force": 58, "zhenchuan_force": 58, "basic_dodge": 56, "luebo_step": 56, "basic_parry": 56},
        "cangming": {"basic_unarmed": 58, "canxing_hand": 58, "basic_force": 58, "hanming_force": 58,
                     "basic_dodge": 58, "anchao_step": 58, "basic_parry": 56},
    }[sect]
    default_enabled = {
        "qixia": {"sword": "shuanglin_sword", "parry": "shuanglin_sword", "force": "suxia_force", "dodge": "lingyan_step"},
        "zhenhe": {"blade": "pilang_blade", "parry": "pilang_blade", "force": "zhenchuan_force", "dodge": "luebo_step"},
        "cangming": {"unarmed": "canxing_hand", "parry": "canxing_hand", "force": "hanming_force", "dodge": "anchao_step"},
    }[sect]
    default_weapon = {"qixia": "suzhou_sword", "zhenhe": "suzhou_blade", "cangming": "suzhou_gloves"}[sect]
    p.skills = kw.pop("skills", default_skills)
    p.enabled = kw.pop("enabled", default_enabled)
    p.weapon = kw.pop("weapon", default_weapon)
    p.armor = kw.pop("armor", "suzhou_armor")
    p.inventory = kw.pop("inventory", {default_weapon: 1, "suzhou_armor": 1, "jiuzhuan_dan": 5, "baidu_pill": 4, "jinchuang": 3})
    for k, v in kw.items():
        setattr(p, k, v)
    refresh(FUXUE, p)
    if "max_neili" not in kw:
        p.max_neili = neili_cap(FUXUE, p)
    p.hp, p.neili, p.jing = p.max_hp, p.max_neili, p.max_jing
    return Game(FUXUE, p, random.Random(0))


def ch3_game(room: str = "ch3_warehouse", sect: str = "zhenhe", **kw) -> Game:
    attrs = kw.pop("attrs", {"str": 22, "con": 22, "dex": 21, "int": 20})
    flags = kw.pop("flags", [
        "p0_helped_meng", "p0_temple_done", "p0_heard_sects", "p0_done",
        "ch1_winter", "ch1_exam_done", "qx_exam_passed", "zh_exam_passed", "cm_exam_passed",
        "ch1_prisoners_freed", "ch1_done", "sq_forge_ch1_done",
        "ch2_spring", "ch2_done", "ch3_autumn",
    ])
    skills = kw.pop("skills", {
        "qixia": {"basic_sword": 74, "shuanglin_sword": 74, "basic_force": 74, "suxia_force": 74,
                  "basic_dodge": 72, "lingyan_step": 72, "basic_parry": 74},
        "zhenhe": {"basic_blade": 74, "pilang_blade": 74, "basic_staff": 74, "suojiang_staff": 72,
                   "basic_force": 74, "zhenchuan_force": 74, "basic_dodge": 72, "luebo_step": 72, "basic_parry": 74},
        "cangming": {"basic_unarmed": 74, "canxing_hand": 74, "basic_force": 74, "hanming_force": 74,
                     "basic_dodge": 74, "anchao_step": 74, "basic_parry": 74},
    }[sect])
    weapon = kw.pop("weapon", {"qixia": "huaiyin_sword", "zhenhe": "huaiyin_blade", "cangming": "huaiyin_gloves"}[sect])
    inv = kw.pop("inventory", {
        weapon: 1, "huaiyin_armor": 1, "furnace_map": 1,
        "jiuzhuan_dan": 6, "dahuan_san": 4, "baidu_pill": 4,
    })
    return ch2_game(
        room=room, sect=sect, attrs=attrs, flags=flags, skills=skills,
        weapon=weapon, armor=kw.pop("armor", "huaiyin_armor"), inventory=inv,
        exp=kw.pop("exp", 720000), vars=kw.pop("vars", {"merit": 28, "renown": 22, "alignment": 8}),
        **kw,
    )


class FuxueChapter2Test(unittest.TestCase):
    def test_spring_migration_and_three_sect_cuiwei_entries(self):
        # Stepping south from ch1_south_pass triggers ch2_spring and relocates Meng & Jiang
        g = ch2_game(room="ch1_south_pass", flags=["p0_done", "ch1_winter", "ch1_done"])
        out = texts(g.do("南"))
        self.assertIn("第二年 · 春", out)
        self.assertIn("ch2_spring", g.player.flags)
        g.player.room = "qs_inn"
        self.assertNotIn("meng_shutong_w1", [m.npc.id for m in g.mobs_here()])
        g.player.room = "qs_herb_stall"
        self.assertNotIn("jiang_wanzhou", [m.npc.id for m in g.mobs_here()])
        g.player.room = "ch2_teahouse"
        self.assertIn("meng_shutong_ch2", [m.npc.id for m in g.mobs_here()])
        g.player.room = "ch2_market"
        self.assertIn("jiang_wanzhou_ch2", [m.npc.id for m in g.mobs_here()])

        # Qixia enters Cuiwei directly via sect credentials
        qx = ch2_game(room="ch2_cuiwei_gate", sect="qixia")
        self.assertIn("不得擅入", texts(qx.do("东")))
        qx.do("问 正道执事 入庄")
        qx.do("东")
        self.assertEqual(qx.player.room, "ch2_cuiwei_hall")

        # Zhenhe gets pass from clerk first
        zh = ch2_game(room="ch2_cuiwei_gate", sect="zhenhe")
        zh.do("问 镇河押镖伙计 凭单")
        zh.do("问 正道执事 入庄")
        zh.do("东")
        self.assertEqual(zh.player.room, "ch2_cuiwei_hall")

        # Cangming can sneak in through broken wall gap OR trigger immediate fight via Topic.fight
        cm_sneak = ch2_game(room="ch2_cuiwei_gate", sect="cangming")
        cm_sneak.do("调查 塌墙破洞")
        cm_sneak.do("南")
        self.assertEqual(cm_sneak.player.room, "ch2_cuiwei_garden")

        cm_fight = ch2_game(room="ch2_cuiwei_gate", sect="cangming")
        cm_fight.do("问 正道执事 入庄")
        cm_fight.do("答 1")
        self.assertTrue(cm_fight.fighting)
        fight_out(cm_fight)
        cm_fight.do("东")
        self.assertEqual(cm_fight.player.room, "ch2_cuiwei_hall")

    def test_cuiwei_clues_taisu_vol1_taihu_stealth_and_snake_general_boss(self):
        g = ch2_game(room="ch2_cuiwei_gate", sect="qixia")
        g.do("调查 塌墙破洞")
        g.do("南")
        self.assertIn("毒血布片", texts(g.do("调查 青紫剑痕")))
        self.assertIn("poison_cloth", g.player.inventory)

        # Study: find ledger clue and hidden Taisu Vol.1
        g.do("东")
        self.assertIn("太湖孤岛", texts(g.do("调查 散落账册")))
        self.assertIn("ch2_cuiwei_checked", g.player.flags)
        self.assertIn("太素浑天诀 · 上卷", texts(g.do("调查 青铜鹤灯")))
        self.assertIn("taisu_vol1", g.player.inventory)

        # Hall: defeat cleaner and read blood tile
        g.do("北")
        play_fight(g, "shuanglin_sword")
        self.assertIn("赤渊", texts(g.do("调查 血书青砖")))
        self.assertIn("ch2_blood_checked", g.player.flags)

        # Jiang Wanzhou analyzes venom -> anti_snake_sachet
        g.player.room = "ch2_market"
        out = texts(g.do("问 姜晚舟 验毒"))
        self.assertIn("辟蛇香囊", out)
        self.assertIn("anti_snake_sachet", g.player.inventory)

        # Mouse Immortal trades reef tip for a jinchuang potion
        g.player.room = "ch2_teahouse"
        g.do("问 钱老耗 太湖")
        out = texts(g.do("答 1"))
        self.assertIn("北岸暗礁", out)
        self.assertIn("ch2_mouse_reef_tip", g.player.flags)
        self.assertIn("ch2_island_route", g.player.flags)

        # Sail to Taihu island, fight shore guards, take reef shortcut to drum tower
        g.player.hp, g.player.neili = g.player.max_hp, g.player.max_neili
        g.player.room = "ch2_taihu_dock"
        g.do("南")
        self.assertEqual(g.player.room, "ch2_island_shore")
        play_fight(g, "shuanglin_sword")
        g.do("调查 潮间暗礁")
        g.do("东")
        g.do("南")
        self.assertEqual(g.player.room, "ch2_drum_tower")
        play_fight(g, "shuanglin_sword")
        out = texts(g.do("调查 青蛇战鼓"))
        self.assertIn("ch2_drum_smashed", g.player.flags)

        # Middle camp: smashing the drum routed island_sword_b
        g.player.hp, g.player.neili = g.player.max_hp, g.player.max_neili
        g.do("西")
        self.assertEqual([m.npc.id for m in g.mobs_here()], ["island_sword_a"])
        play_fight(g, "shuanglin_sword")

        # Refresh and restock pills before Snake General boss fight; verify both weaknesses trigger
        g.player.hp, g.player.neili = g.player.max_hp, g.player.max_neili
        g.player.inventory["jiuzhuan_dan"] = 5
        g.player.inventory["baidu_pill"] = 4
        enter_out = texts(g.do("南"))
        self.assertEqual(g.player.room, "ch2_snake_altar")
        self.assertIn("辟蛇香囊", enter_out)
        self.assertIn("鼓台早已沉寂", enter_out)
        out = play_fight(g, "shuanglin_sword")
        self.assertIn("kill:liu_qinglin", g.player.flags)
        self.assertIn("ch2_done", g.player.flags)
        self.assertIn("碧鳞软剑脱手", out)
        self.assertIn("liu_snake_sword", g.ground_here())
        self.assertIn("jade_dark_token", g.player.inventory)
        self.assertIn("bilin_full_manual", g.player.inventory)

        # Remaining island guards scatter once Snake General falls
        g.do("北")
        self.assertEqual(g.mobs_here(), [])

        # Verify book need gate on bilin_full_manual (basic_sword>=45, attr:dex>=19)
        g.player.skills["basic_sword"] = 30
        self.assertIn("参悟不透", texts(g.do("研读 碧鳞剑全谱 1")))
        g.player.skills["basic_sword"] = 58
        self.assertIn("研读了 1 遍", texts(g.do("研读 碧鳞剑全谱 1")))

    def test_cuiwei_journal_and_ferryman_only_use_discovered_evidence(self):
        g = ch2_game(room="ch2_cuiwei_gate", sect="cangming")
        for cmd in ("调查 塌墙破洞", "南", "东"):
            g.do(cmd)
        out = texts(g.do("调查 散落账册"))
        self.assertIn("六口箱子", out)
        self.assertNotIn("赤渊", out)
        g.do("北")
        play_fight(g, "canxing_hand")
        self.assertIn("等血干了", texts(g.do("调查 血书青砖")))
        self.assertIn("护院留下了「赤渊」", texts(g.do("记事")))
        g.player.room = "ch2_taihu_dock"
        self.assertIn("我闭着眼也摇得进去", texts(g.do("问 太湖老渔翁 渡湖")))
        g.do("南")
        self.assertEqual(g.player.room, "ch2_island_shore")

    def test_cargo_inspection_on_return_from_island_only_once(self):
        g = ch2_game(room="ch2_island_shore", flags=["ch2_spring", "ch2_done", "kill:liu_qinglin"])
        self.assertIn("六口都是空的", texts(g.do("北")))
        g.do("北")
        self.assertNotIn("六口都是空的", texts(g.do("南")))

    def test_ch2_guhong_large_sidequest_zither_and_alley(self):
        g = ch2_game(room="ch2_teahouse", sect="cangming")
        g.do("问 孟疏桐 盲眼琴师")
        self.assertIn("sq_guhong_met", g.player.flags)

        # Rescue blind musician in old garden from 1v2 ambush (walk west from market)
        g.player.room = "ch2_market"
        g.do("西")
        self.assertTrue(g.fighting)
        play_fight(g, "canxing_hand")
        self.assertIn("sq_guhong_saved", g.player.flags)
        out = texts(g.do("问 盲眼老琴师 旧事"))
        self.assertIn("孤鸿玉佩", out)
        self.assertIn("guhong_jade", g.player.inventory)
        self.assertIn("sq_guhong_ch2_done", g.player.flags)

        # White Tingyu zither string sidequest -> shuyu_manual
        g.player.room = "ch2_music_lane"
        g.do("问 白听雨 琴弦")
        g.player.room = "ch2_cuiwei_garden"
        g.do("调查 焦黑琴匣")
        self.assertIn("old_zither_string", g.player.inventory)
        g.player.room = "ch2_music_lane"
        out = texts(g.do("问 白听雨 琴弦"))
        self.assertIn("疏雨行图录", out)
        self.assertIn("shuyu_manual", g.player.inventory)
        self.assertIn("研读了 1 遍", texts(g.do("研读 疏雨行图录 1")))

        # Dark alley elite -> cuogu_manual via won-event
        g.player.hp, g.player.neili = g.player.max_hp, g.player.max_neili
        g.do("南")
        out = play_fight(g, "canxing_hand")
        self.assertIn("错骨分筋残册", out)
        self.assertIn("cuogu_manual", g.player.inventory)
        self.assertIn("研读了 1 遍", texts(g.do("研读 错骨分筋残册 1")))

    def test_multi_vendor_trading_in_ch2_market(self):
        from wuxia.ui.menus import shop_menu

        g = ch2_game(room="ch2_market", money=200, inventory={"jinchuang": 1, "zhuan_order": 1})
        jiang = next(m for m in g.mobs_here() if m.npc.id == "jiang_wanzhou_ch2")

        # shop_menu passes the specific vendor iid in buy/sell commands and shows item stats
        menu = shop_menu(g, jiang.iid)
        self.assertIsNotNone(menu)
        self.assertIn(f"buy {jiang.iid} baidu_pill", menu.body)
        self.assertIn(f"sell {jiang.iid} jinchuang", menu.body)
        self.assertIn("气血 +160、解蛇毒、解流血、解破绽", menu.body)
        merch = next(m for m in g.mobs_here() if m.npc.id == "suzhou_merchant")
        merch_menu = shop_menu(g, merch.iid)
        self.assertIn("剑法 · 伤害 +28", merch_menu.body)
        self.assertIn("护具 · 防御 +17", merch_menu.body)

        # list without args shows both vendors and stats; look inspects shop goods before buying
        both = texts(g.do("list"))
        self.assertIn("姑苏行商的货物", both)
        self.assertIn("姜晚舟的货物", both)
        self.assertIn("气血 +160", both)
        self.assertIn("伤害 +28", texts(g.do("看 姑苏秋霜剑")))
        only_jiang = texts(g.do("list 姜晚舟"))
        self.assertIn("姜晚舟的货物", only_jiang)
        self.assertNotIn("姑苏行商的货物", only_jiang)

        # Buying Jiang's exclusive item works via menu command and plain typed command
        out = texts(g.do(f"buy {jiang.iid} baidu_pill"))
        self.assertIn("百毒清心丸", out)
        self.assertEqual(g.player.inventory.get("baidu_pill"), 1)
        out = texts(g.do("买 百毒清心丸"))
        self.assertIn("百毒清心丸", out)
        self.assertEqual(g.player.inventory.get("baidu_pill"), 2)

        # Short on money when buying from Jiang -> Jiang speaks, not 姑苏行商
        g.player.money = 1
        out = texts(g.do(f"buy {jiang.iid} jinchuang"))
        self.assertIn("姜晚舟说道", out)
        self.assertNotIn("姑苏行商", out)

        # Trying to sell a unique item to Jiang -> Jiang refuses, not 姑苏行商
        out = texts(g.do(f"sell {jiang.iid} zhuan_order"))
        self.assertIn("姜晚舟摆摆手", out)
        self.assertNotIn("姑苏行商", out)


class FuxueChapter3Test(unittest.TestCase):
    def test_ch3_sect_elder_isolation_and_no_tier1_arts_until_ch4(self):
        for sect, expected_id in (("qixia", "qx_elder_ch3"), ("zhenhe", "zh_leader_ch3"), ("cangming", "cm_envoy_ch3")):
            g = ch3_game(room="ch3_warehouse", sect=sect)
            self.assertEqual([m.npc.id for m in g.mobs_here()], [expected_id])
            # No tier-1 (grade 3) skill is taught in Chapter 3
            elder = g.mobs_here()[0]
            self.assertTrue(all(FUXUE.skills[sid].grade <= 2 for sid in elder.npc.teaches))

    def test_ch3_meng_injury_bug_weaknesses_tie_jiatuo_and_zhuan_order(self):
        # Stepping west from ch2_taihu_dock triggers ch3_autumn
        entry = ch2_game(room="ch2_taihu_dock", flags=["ch1_done", "ch2_spring", "ch2_done"])
        out = texts(entry.do("西"))
        self.assertIn("第二年 · 秋", out)
        self.assertIn("ch3_autumn", entry.player.flags)

        g = ch3_game(room="ch3_warehouse", sect="zhenhe")
        g.do("问 雷震川 局势")
        self.assertIn("ch3_heard_crisis", g.player.flags)

        # Blackwater bank: defend refugees with Meng Shutong -> Meng injured and moved to clinic
        g.do("西")
        self.assertIn("meng_shutong_ch3_front", [m.npc.id for m in g.mobs_here()])
        out = play_fight(g, "pilang_blade")
        self.assertIn("ch3_meng_injured", g.player.flags)
        self.assertIn("左肩", out)
        self.assertIn("两条援船", out)
        self.assertNotIn("meng_shutong_ch3_front", [m.npc.id for m in g.mobs_here()])

        # Visit clinic: Meng Shutong is recovering, Jiang Wanzhou gives armor shatter powder
        g.player.room = "ch3_clinic"
        self.assertIn("meng_shutong_ch3_hurt", [m.npc.id for m in g.mobs_here()])
        meng_out = texts(g.do("问 孟疏桐 伤势"))
        self.assertNotIn("孟疏桐说道：「你告诉他", meng_out)
        self.assertIn("半截芦苇落在铺上", meng_out)
        self.assertIn("孟疏桐往里挪了挪", meng_out)
        self.assertIn("ch3_meng_visited", g.player.flags)
        out = texts(g.do("问 姜晚舟 虫金刚"))
        self.assertIn("破甲寒硝散", out)
        self.assertIn("ch3_shatter_powder", g.player.inventory)

        # Reed maze -> bug den -> burn mother bug censer & get vault key -> unlock vault for hanyue_manual
        g.player.hp, g.player.neili = g.player.max_hp, g.player.max_neili
        g.player.room = "ch3_blackwater_bank"
        g.do("北")
        play_fight(g, "pilang_blade")
        g.player.hp, g.player.neili = g.player.max_hp, g.player.max_neili
        g.do("西")
        self.assertEqual(g.player.room, "ch3_bug_den")
        play_fight(g, "pilang_blade")
        out = texts(g.do("调查 母蛊香炉"))
        self.assertIn("ch3_bug_burned", g.player.flags)
        self.assertIn("vault_key", g.player.inventory)

        g.do("东")
        g.do("调查 私库乌铁门")
        g.do("北")
        self.assertEqual(g.player.room, "ch3_vault_room")
        out = texts(g.do("调查 黑铁秘匣"))
        self.assertIn("撼岳棒图谱", out)
        self.assertIn("hanyue_manual", g.player.inventory)
        self.assertIn("研读了 1 遍", texts(g.do("研读 撼岳棒图谱 1")))

        # Mud fort: burning censer routed iron_guard_b
        g.player.hp, g.player.neili = g.player.max_hp, g.player.max_neili
        g.player.room = "ch3_bug_den"
        g.do("南")
        self.assertEqual([m.npc.id for m in g.mobs_here()], ["iron_guard_a"])
        play_fight(g, "pilang_blade")

        # Iron hall: Tie Jiatuo boss fight with both weaknesses
        g.player.hp, g.player.neili = g.player.max_hp, g.player.max_neili
        enter_out = texts(g.do("西"))
        self.assertEqual(g.player.room, "ch3_iron_hall")
        self.assertIn("母蛊香炉已被焚毁", enter_out)
        self.assertIn("破甲寒硝散", enter_out)
        out = play_fight(g, "pilang_blade")
        self.assertIn("kill:tie_jiatuo", g.player.flags)
        self.assertIn("black_silver_ledger", g.player.inventory)
        self.assertIn("jincan_manual", g.player.inventory)
        self.assertIn("研读了 1 遍", texts(g.do("研读 金蚕甲秘录 1")))

        # Remaining mud fort guards scatter after Tie Jiatuo falls
        g.do("东")
        self.assertEqual(g.mobs_here(), [])

        # Turn in ledger at warehouse -> zhuan_order granted, ch3_done unlocks north pass
        g.player.room = "ch3_warehouse"
        out = texts(g.do("问 雷震川 账簿"))
        self.assertIn("ch3_done", g.player.flags)
        self.assertIn("ch3_zhuan_granted", g.player.flags)
        self.assertIn("zhuan_order", g.player.inventory)
        self.assertIn("待入冬北上", out)
        g.do("北")
        self.assertEqual(g.player.room, "ch3_north_pass")
        # After ch3_done, Meng Shutong no longer warns about Tie Jiatuo as still alive
        g.player.room = "ch3_clinic"
        after_out = texts(g.do("问 孟疏桐 伤势"))
        self.assertIn("既已伏诛", after_out)
        self.assertNotIn("阁下千万小心", after_out)

    def test_blackwater_rescue_before_briefing(self):
        for sect, elder, art in (("qixia", "清衡长老", "shuanglin_sword"),
                                 ("zhenhe", "雷震川", "pilang_blade"),
                                 ("cangming", "厉沉舟", "canxing_hand")):
            with self.subTest(sect=sect):
                g = ch3_game(sect=sect)
                self.assertIn("赤脚船工", texts(g.do("西")))
                self.assertIn("两条援船", play_fight(g, art))
                g.do("东")
                out = texts(g.do(f"问 {elder} 局势"))
                self.assertIn("孟", out)
                self.assertNotIn("ch3_heard_crisis", g.player.flags)
                self.assertNotIn("赤脚船工", texts(g.do("西")))

    def test_ghost_market_note_changes_ledger_reading_without_gating_turn_in(self):
        for visit_market in (False, True):
            with self.subTest(visit_market=visit_market):
                g = ch3_game()
                if visit_market:
                    g.do("南")
                    g.do("问 鬼市船夫 暗语")
                    g.do("南")
                    self.assertIn("淮字十七", texts(g.do("调查 半张银票")))
                g.player.room = "ch3_mud_fort"
                g.do("西")
                out = play_fight(g, "pilang_blade")
                self.assertIn("淮字十七", out)
                self.assertEqual("沉船里那个船工" in out, visit_market)
                self.assertEqual("【残票对账】" in out, visit_market)
                g.player.room = "ch3_warehouse"
                g.do("问 雷震川 账簿")
                self.assertIn("zhuan_order", g.player.inventory)

    def test_ch3_ghost_ship_mouse_immortal_both_paths_and_yan_sandao(self):
        # 1. Expose Mouse Immortal with furnace_map
        g = ch3_game(room="ch3_inn", sect="qixia")
        g.do("问 临河掌柜 鬼市")
        g.player.room = "ch3_ghost_pier"
        g.do("问 鬼市船夫 暗语")
        g.do("南")
        g.do("西")
        self.assertEqual(g.player.room, "ch3_auction_hold")
        g.do("问 钱老耗 陨铁")
        out = texts(g.do("答 1"))
        self.assertIn("玄冰陨铁", out)
        self.assertIn("cold_meteor_iron", g.player.inventory)
        self.assertIn("sq_forge_ch3_done", g.player.flags)
        # Mouse Immortal slips away once exposed
        self.assertNotIn("mouse_ch3", [m.npc.id for m in g.mobs_here()])

        # 2. Fight Mouse Immortal via Topic.fight -> flees with Zhichi step, drops true meteor iron
        g2 = ch3_game(room="ch3_auction_hold", sect="cangming", attrs={"str": 22, "con": 22, "dex": 24, "int": 16},
                      inventory={"huaiyin_gloves": 1, "huaiyin_armor": 1, "jiuzhuan_dan": 4})
        g2.do("问 钱老耗 陨铁")
        g2.do("答 1")
        self.assertTrue(g2.fighting)
        out = fight_out(g2)
        self.assertIn("玄冰陨铁", out)
        self.assertIn("cold_meteor_iron", g2.player.inventory)
        self.assertIn("ch3_mouse_cornered", g2.player.flags)

        # 3. Yan Sandao duel via Topic.fight -> awards gudeng_manual
        g.player.room = "ch3_gamble_deck"
        g.do("问 严三刀 赌斗")
        g.do("答 1")
        self.assertTrue(g.fighting)
        out = fight_out(g)
        self.assertIn("孤灯夜行刀谱", out)
        self.assertIn("gudeng_manual", g.player.inventory)

    def test_grinding_spots_rare_spawns_and_hidden_drops_across_ch1_to_ch3(self):
        # Ch2 reed cove is reachable from ch2_taihu_dock BEFORE unlocking the island AND stays populated after boss
        g = ch2_game(room="ch2_taihu_dock", flags=["ch1_done", "ch2_spring"])
        g.do("东")
        self.assertEqual(g.player.room, "ch2_reed_cove")
        self.assertFalse(g.fighting)  # non-aggressive grinding spot
        self.assertTrue({"taihu_pirate_a", "taihu_pirate_b"}.issubset({m.npc.id for m in g.mobs_here()}))

        # Ch2 martial court sparring via Topic.fight yields cleanly at flee_at
        g.player.room = "ch2_suzhou_gate"
        g.do("西")
        self.assertEqual(g.player.room, "ch2_martial_court")
        g.do("问 陆青云 切磋")
        g.do("答 1")
        self.assertTrue(g.fighting)
        out = fight_out(g)
        self.assertIn("承让了", out)

        # Post-boss Ch2 reed cove & Ch3 canal road remain non-aggressive permanent grinding zones
        g_post = ch2_game(room="ch2_reed_cove", flags=["ch1_done", "ch2_spring", "kill:liu_qinglin", "ch2_done"])
        self.assertTrue({"taihu_pirate_a", "taihu_pirate_b"}.issubset({m.npc.id for m in g_post.mobs_here()}))
        g3 = ch3_game(room="ch3_canal_road", flags=["ch1_done", "ch2_done", "ch3_autumn", "kill:tie_jiatuo", "ch3_done"])
        self.assertFalse(g3.fighting)
        self.assertTrue({"canal_raider_a", "canal_raider_b"}.issubset({m.npc.id for m in g3.mobs_here()}))

        # Each chapter 1..3 has a chance<1 rare encounter mob and rare (<0.1) drops including permanent stat pills
        for rare_id in ("snow_bear", "taihu_blackloach", "canal_pole_king"):
            npc = FUXUE.npcs[rare_id]
            self.assertLess(npc.chance, 1.0)
            self.assertFalse(npc.once)
            self.assertTrue(any(p < 0.1 for _, p in npc.loot))

        # Money pouches scale up across chapters (28 -> 85 -> 160)
        self.assertLess(FUXUE.items["silver_pouch"].money, FUXUE.items["heavy_purse"].money)
        self.assertLess(FUXUE.items["heavy_purse"].money, FUXUE.items["canal_silver_box"].money)

        # Eating a permanent attribute pill raises the attribute permanently
        before_dex = g.player.attrs["dex"]
        g.add_item("taihu_lotus")
        out = texts(g.do("服用 太湖碧莲子"))
        self.assertIn("身法 +1", out)
        self.assertEqual(g.player.attrs["dex"], before_dex + 1)

    def test_ch3_ghost_market_bookman_prices_stats_and_read_gates(self):
        from wuxia.ui.menus import shop_menu

        g = ch3_game(room="ch3_auction_hold", money=8000,
                     skills={"basic_force": 50, "basic_sword": 45, "basic_unarmed": 45, "basic_dodge": 45},
                     attrs={"str": 19, "con": 18, "dex": 19, "int": 18})
        bookman = next(m for m in g.mobs_here() if m.npc.id == "ghost_bookman")
        menu = shop_menu(g, bookman.iid)
        self.assertIsNotNone(menu)
        # Shows tier, cap, and lock hint for unmet book need; no bulk-buy button for books
        self.assertIn("秘籍（一流）· 「玄渊归息诀」至 95 级 · 眼下火候未到", menu.body)
        self.assertNotIn("买 5", menu.body)
        self.assertIn("6000 两", menu.body)
        self.assertIn("1240 两", menu.body)
        self.assertIn("1160 两", menu.body)
        self.assertIn("1120 两", menu.body)

        # Bulk-buying a book is refused; buying once marks it as owned
        self.assertIn("只此一册", texts(g.do(f"buy {bookman.iid} xuanyuan_manual 5")))
        g.do(f"buy {bookman.iid} xuanyuan_manual")
        self.assertEqual(g.player.money, 8000 - 6000)
        self.assertIn("（已有）", shop_menu(g, bookman.iid).body)
        self.assertIn("只此一册", texts(g.do(f"buy {bookman.iid} xuanyuan_manual")))
        self.assertIn("根基尚浅", texts(g.do("研读 玄渊归息诀秘本 1")))
        g.player.skills["basic_force"] = 60
        g.player.attrs["con"] = 20
        self.assertIn("研读了 1 遍", texts(g.do("研读 玄渊归息诀秘本 1")))
        self.assertIn("xuanyuan_force", g.player.skills)
        # All grade-3 (一流) arts in fuxue have at least 4 distinct realm stages
        for sk in FUXUE.skills.values():
            if sk.grade == 3:
                self.assertGreaterEqual(len(sk.stages), 4, sk.id)

        # Buy and read a Tier-2 black market book
        g.do(f"buy {bookman.iid} qiushui_manual")
        self.assertEqual(g.player.money, 8000 - 6000 - 1240)
        self.assertIn("研读了 1 遍", texts(g.do("研读 秋水惊鸿剑谱 1")))
        self.assertIn("qiushui_sword", g.player.skills)

        # Taking vault_key from den_floor_key first does not repeat key text when burning censer
        g_den = ch3_game(room="ch3_bug_den", flags=["ch3_autumn", "kill:bug_keeper"])
        self.assertIn("黑水私库铜钥", texts(g_den.do("调查 台底铜钥")))
        burn_out = texts(g_den.do("调查 母蛊香炉"))
        self.assertIn("ch3_bug_burned", g_den.player.flags)
        self.assertNotIn("黑水私库铜钥", burn_out)


if __name__ == "__main__":
    unittest.main()
