"""Chapter 4 「雪夜覆巢」 and Chapter 5 「荒渊残卷」 of 《千山覆雪》 (wuxia/worlds/fuxue)."""

import unittest

from wuxia.engine import Game, load_world

from .helpers import texts
from .test_fuxue_ch2_ch3 import ch2_game

FUXUE = load_world("fuxue")


def play_fight(g: Game, art: str = "") -> str:
    """Fight like a real player: open with 动手, fire perform when ready, eat a pill when low."""
    out = ""
    if g.held:
        out += texts(g.do("动手"))
    for _ in range(160):
        if not g.fighting:
            break
        p = g.player
        if p.hp < p.max_hp * 0.45:
            for pill in ("chiyuan_panacea", "xuelian_elixir", "baidu_pill", "jiuzhuan_dan", "jinchuang"):
                if p.inventory.get(pill):
                    out += texts(g.do(f"eat {pill}"))
                    break
        if art and not p.cooldowns.get(art) and p.neili >= FUXUE.skills[art].perform.cost:
            out += texts(g.do(f"perform {art}"))
        out += texts(g.tick())
    return out


def ch4_game(room: str = "ch4_sect_camp", sect: str = "qixia", **kw) -> Game:
    attrs = kw.pop("attrs", {"str": 23, "con": 23, "dex": 23, "int": 23})
    flags = kw.pop("flags", [
        "p0_helped_meng", "p0_temple_done", "p0_heard_sects", "p0_done",
        "ch1_winter", "ch1_exam_done", "qx_exam_passed", "zh_exam_passed", "cm_exam_passed",
        "ch1_prisoners_freed", "ch1_done", "sq_forge_ch1_done",
        "ch2_spring", "ch2_done", "sq_guhong_ch2_done",
        "ch3_autumn", "ch3_done", "sq_forge_ch3_done", "ch3_mouse_exposed",
        "ch4_winter",
    ])
    skills = kw.pop("skills", {
        "qixia": {"basic_sword": 88, "shuanglin_sword": 75, "yujing_sword": 86,
                  "basic_force": 88, "suxia_force": 75, "qingwei_force": 86,
                  "basic_dodge": 86, "lingyan_step": 75, "chuanyun_step": 84, "basic_parry": 86},
        "zhenhe": {"basic_blade": 88, "pilang_blade": 84, "basic_staff": 88, "suojiang_staff": 82,
                   "basic_force": 88, "zhenchuan_force": 75, "dahe_force": 86,
                   "basic_dodge": 86, "luebo_step": 75, "canglan_step": 86, "basic_parry": 86},
        "cangming": {"basic_unarmed": 88, "canxing_hand": 75, "chiyuan_palm": 86,
                     "basic_force": 88, "hanming_force": 75, "xuanyuan_force": 86,
                     "basic_dodge": 86, "anchao_step": 75, "taming_step": 86, "basic_parry": 86},
    }[sect])
    enabled = kw.pop("enabled", {
        "qixia": {"sword": "yujing_sword", "parry": "yujing_sword", "force": "qingwei_force", "dodge": "chuanyun_step"},
        "zhenhe": {"blade": "pilang_blade", "parry": "pilang_blade", "force": "dahe_force", "dodge": "canglan_step"},
        "cangming": {"unarmed": "chiyuan_palm", "parry": "chiyuan_palm", "force": "xuanyuan_force", "dodge": "taming_step"},
    }[sect])
    weapon = kw.pop("weapon", {"qixia": "hanshan_sword", "zhenhe": "hanshan_blade", "cangming": "hanshan_gloves"}[sect])
    inv = kw.pop("inventory", {
        weapon: 1, "hanshan_armor": 1, "zhuan_order": 1,
        "guhong_jade": 1, "cold_meteor_iron": 1, "taisu_vol1": 1,
        "xuelian_elixir": 6, "yuanshen_dan": 4, "baidu_pill": 4,
    })
    return ch2_game(
        room=room, sect=sect, attrs=attrs, flags=flags, skills=skills, enabled=enabled,
        weapon=weapon, armor=kw.pop("armor", "hanshan_armor"), inventory=inv,
        exp=kw.pop("exp", 1600000), pot=kw.pop("pot", 2000), money=kw.pop("money", 1200),
        vars=kw.pop("vars", {"merit": 42, "renown": 32, "alignment": 10, "favor_jiang": 3, "favor_meng": 4}),
        **kw,
    )


def ch5_game(room: str = "ch5_refuge_camp", sect: str = "qixia", **kw) -> Game:
    attrs = kw.pop("attrs", {"str": 26, "con": 26, "dex": 26, "int": 26})
    flags = kw.pop("flags", [
        "p0_helped_meng", "p0_temple_done", "p0_heard_sects", "p0_done",
        "ch1_winter", "ch1_exam_done", "qx_exam_passed", "zh_exam_passed", "cm_exam_passed",
        "ch1_prisoners_freed", "ch1_done", "sq_forge_ch1_done",
        "ch2_spring", "ch2_done", "sq_guhong_ch2_done",
        "ch3_autumn", "ch3_done", "sq_forge_ch3_done", "ch3_mouse_exposed",
        "ch4_winter", "ch4_boss_beaten", "ch4_meng_farewell", "ch4_meng_sacrificed", "ch4_done",
        "sq_guhong_ch4_done", "ch5_spring",
    ])
    skills = kw.pop("skills", {
        "qixia": {"basic_sword": 104, "shuanglin_sword": 80, "yujing_sword": 102,
                  "basic_force": 104, "suxia_force": 80, "qingwei_force": 102,
                  "basic_dodge": 102, "lingyan_step": 80, "chuanyun_step": 100, "basic_parry": 102},
        "zhenhe": {"basic_blade": 104, "pilang_blade": 92, "yinxue_blade": 102,
                   "basic_staff": 104, "suojiang_staff": 92, "qingtian_staff": 100,
                   "basic_force": 104, "zhenchuan_force": 80, "dahe_force": 102,
                   "basic_dodge": 102, "luebo_step": 80, "canglan_step": 102, "basic_parry": 102},
        "cangming": {"basic_unarmed": 104, "canxing_hand": 80, "chiyuan_palm": 102,
                     "basic_force": 104, "hanming_force": 80, "xuanyuan_force": 102,
                     "basic_dodge": 102, "anchao_step": 80, "taming_step": 102, "basic_parry": 102},
    }[sect])
    enabled = kw.pop("enabled", {
        "qixia": {"sword": "yujing_sword", "parry": "yujing_sword", "force": "qingwei_force", "dodge": "chuanyun_step"},
        "zhenhe": {"blade": "yinxue_blade", "parry": "yinxue_blade", "force": "dahe_force", "dodge": "canglan_step"},
        "cangming": {"unarmed": "chiyuan_palm", "parry": "chiyuan_palm", "force": "xuanyuan_force", "dodge": "taming_step"},
    }[sect])
    weapon = kw.pop("weapon", {"qixia": "chiyuan_sword", "zhenhe": "chiyuan_blade", "cangming": "chiyuan_gloves"}[sect])
    inv = kw.pop("inventory", {
        weapon: 1, "chiyuan_armor": 1, "zhuan_order": 1,
        "guhong_jade": 1, "guhong_notes": 1, "cold_meteor_iron": 1,
        "taisu_vol1": 1, "taisu_vol2": 1, "meng_blood_note": 1, "meng_tassel": 1,
        "xuelian_elixir": 6, "yuanshen_dan": 4, "chiyuan_panacea": 6, "baidu_pill": 4,
    })
    return ch4_game(
        room=room, sect=sect, attrs=attrs, flags=flags, skills=skills, enabled=enabled,
        weapon=weapon, armor=kw.pop("armor", "chiyuan_armor"), inventory=inv,
        exp=kw.pop("exp", 3200000), pot=kw.pop("pot", 4000), money=kw.pop("money", 2500),
        vars=kw.pop("vars", {"merit": 64, "renown": 45, "alignment": 12, "favor_jiang": 6, "favor_meng": 7}),
        **kw,
    )


class FuxueChapter4Test(unittest.TestCase):
    def test_winter_entry_and_ch3_migration(self):
        g = ch4_game(
            room="ch3_north_pass",
            flags=["p0_done", "ch1_done", "ch2_done", "ch3_autumn", "ch3_done"],
        )
        out = texts(g.do("北"))
        self.assertIn("第二年 · 冬", out)
        self.assertIn("ch4_winter", g.player.flags)
        # Ch 3 Jiang, Meng, and Lei migrated away from Huaiyin once ch4_winter is set
        g.player.room = "ch3_clinic"
        ids_clinic = [m.npc.id for m in g.mobs_here()]
        self.assertNotIn("jiang_wanzhou_ch3", ids_clinic)
        self.assertNotIn("meng_shutong_ch3_hurt", ids_clinic)
        g.player.room = "ch3_warehouse"
        self.assertNotIn("zh_leader_ch3", [m.npc.id for m in g.mobs_here()])
        # They are now in ch4_sect_camp (for zhenhe player)
        g.player.sect = "zhenhe"
        g.player.room = "ch4_sect_camp"
        camp_ids = [m.npc.id for m in g.mobs_here()]
        self.assertIn("zh_leader_ch4", camp_ids)
        self.assertIn("meng_shutong_ch4", camp_ids)
        self.assertIn("jiang_wanzhou_ch4", camp_ids)

    def test_three_sects_tier1_teaching_and_refusals(self):
        cases = [
            ("qixia", "沈明渊", "yujing_sword", "qingwei_force", "shuanglin_sword", "suxia_force"),
            ("zhenhe", "雷震川", "dahe_force", "canglan_step", "zhenchuan_force", "luebo_step"),
            ("cangming", "厉无涯", "chiyuan_palm", "taming_step", "canxing_hand", "anchao_step"),
        ]
        for sect, master, sk1, sk2, pre1, pre2 in cases:
            # Missing zhuan_order -> refused
            g_low = ch4_game(
                room="ch4_sect_camp", sect=sect,
                skills={"basic_sword": 70, "basic_blade": 70, "basic_staff": 70, "basic_unarmed": 70,
                        "basic_force": 70, "basic_dodge": 70, "basic_parry": 70,
                        pre1: 60, pre2: 60},
                inventory={},
                vars={"merit": 40, "renown": 20, "alignment": 5},
            )
            out = texts(g_low.do(f"学 {master} {FUXUE.skills[sk1].name} 1"))
            self.assertIn("真传令", out)
            self.assertEqual(g_low.player.skills.get(sk1, 0), 0)

            # With zhuan_order + prerequisites -> can learn both Tier-1 arts
            g_ok = ch4_game(
                room="ch4_sect_camp", sect=sect,
                skills={"basic_sword": 80, "basic_blade": 80, "basic_staff": 80, "basic_unarmed": 80,
                        "basic_force": 80, "basic_dodge": 80, "basic_parry": 80,
                        pre1: 62, pre2: 62},
                inventory={"zhuan_order": 1},
                vars={"merit": 40, "renown": 20, "alignment": 5},
            )
            texts(g_ok.do(f"学 {master} {FUXUE.skills[sk1].name} 1"))
            texts(g_ok.do(f"学 {master} {FUXUE.skills[sk2].name} 1"))
            self.assertGreaterEqual(g_ok.player.skills.get(sk1, 0), 1)
            self.assertGreaterEqual(g_ok.player.skills.get(sk2, 0), 1)

    def test_ch4_guhong_stele_and_ant_tunnel_sabotage(self):
        g = ch4_game(room="ch4_stele_pavilion")
        out = texts(g.do("调查 风蚀残碑 嵌入玉佩"))
        self.assertIn("顾孤鸿手札", out)
        self.assertIn("guhong_notes", g.player.inventory)
        self.assertIn("sq_guhong_ch4_done", g.player.flags)

        # Enter ant tunnel, defeat sappers, smash smoke jars, grab forged draft & taisu_vol2
        g.player.room = "ch4_side_cloister"
        texts(g.do("北"))
        play_fight(g, "yujing_sword")
        self.assertIn("kill:ant_sapper_a", g.player.flags)
        self.assertIn("kill:ant_sapper_b", g.player.flags)
        texts(g.do("调查 毒烟火油罐 毁掉毒罐"))
        self.assertIn("ch4_ant_trap_broken", g.player.flags)
        texts(g.do("调查 暗穴木案 搜查木案"))
        self.assertIn("forged_treason_draft", g.player.inventory)
        self.assertIn("ch4_forged_found", g.player.flags)
        texts(g.do("调查 暗穴木案 开启暗匣"))
        self.assertIn("taisu_vol2", g.player.inventory)

    def test_ch4_main_temple_twist_meng_sacrifice_and_shelter(self):
        g = ch4_game(
            room="ch4_main_temple",
            flags=[
                "p0_done", "ch1_done", "ch2_done", "ch3_done", "ch4_winter",
                "ch4_heard_summons", "ch4_ant_trap_broken", "ch4_forged_found",
            ],
            inventory={
                "hanshan_sword": 1, "hanshan_armor": 1, "forged_treason_draft": 1,
                "xuelian_elixir": 8, "yuanshen_dan": 4, "baidu_pill": 4,
            },
        )
        # West exit locked before ambush beaten
        self.assertIn("突围", texts(g.do("西")))

        # Confront Yan Qinghe -> slip of tongue -> ambush springs immediately with dual weaknesses!
        out = texts(g.do("问 晏清河 对质"))
        self.assertIn("东岸四十、西岸六十", out)
        out = texts(g.do("答 1"))
        self.assertIn("从我手里接过去", out)
        self.assertIn("ch4_ambush_sprung", g.player.flags)
        self.assertIn("ch4_yan_slipped", g.player.flags)
        self.assertIn("毒烟火油罐", out)
        self.assertIn("伪信暗记", out)

        # Fight Kumu (flee_at=0.35) + ambush guard
        play_fight(g, "yujing_sword")
        self.assertIn("ch4_boss_beaten", g.player.flags)
        self.assertIn("弓手", texts(g.do("南")))
        self.assertNotIn("ch4_sect_camp", g.reachable(g.player.room))

        # Escape west to back cellar -> emergency herb pouch + Meng Shutong farewell
        texts(g.do("西"))
        self.assertEqual(g.player.room, "ch4_back_cellar")
        texts(g.do("调查 备用药囊 取用"))
        self.assertIn("cellar_remedy", g.player.inventory)
        self.assertNotIn("cellar_herb_pouch", [o.id for o in g.props_here()])
        self.assertIn("孟疏桐", texts(g.do("北")))  # locked until farewell
        texts(g.do("问 孟疏桐 突围"))
        self.assertEqual(g.player.inventory["meng_blood_note"], 1)
        self.assertEqual(g.player.inventory["meng_tassel"], 1)
        texts(g.do("答 1"))
        self.assertIn("ch4_meng_farewell", g.player.flags)

        # Push north onto snow bridge -> defeat Yuheng pursuers -> sacrifice event & relics
        texts(g.do("北"))
        self.assertEqual(g.player.room, "ch4_snow_bridge")
        play_fight(g, "yujing_sword")
        self.assertIn("ch4_meng_sacrificed", g.player.flags)
        self.assertEqual(g.player.inventory["meng_blood_note"], 1)
        self.assertEqual(g.player.inventory["meng_tassel"], 1)
        self.assertIn("闸石", texts(g.do("南")))
        # Safety fallback object must NOT appear when event already gave relics
        self.assertNotIn("fallen_meng_relics", [o.id for o in g.props_here()])

        # North to herb cellar -> Jiang Wanzhou -> ch4_done unlocks west to ch5
        texts(g.do("北"))
        self.assertEqual(g.player.room, "ch4_herb_cellar")
        self.assertIn("姜晚舟", texts(g.do("西")))
        texts(g.do("问 姜晚舟 雪夜"))
        self.assertIn("ch4_done", g.player.flags)
        self.assertIn("ch4_sect_camp", g.reachable(g.player.room))
        # West now opens into Ch 5 and sets ch5_spring!
        out = texts(g.do("西"))
        self.assertEqual(g.player.room, "ch5_chiyuan_pass")
        self.assertIn("第三年 · 春", out)
        self.assertIn("ch5_spring", g.player.flags)

    def test_temple_witnesses_and_retreat_without_the_draft(self):
        g = ch4_game(room="ch4_temple_courtyard")
        self.assertIn("画押", texts(g.do("北")))
        self.assertTrue(g.open("south"))
        g.do("问 晏清河 对质")
        self.assertIn("从我手里接过去", texts(g.do("答 1")))
        g.do("逃跑")
        self.assertEqual(g.player.room, "ch4_temple_courtyard")
        self.assertIn("下山的路断了", texts(g.do("南")))
        self.assertNotIn("ch4_sect_camp", g.reachable(g.player.room))
        # Once the ambush has sprung, Meng and Jiang have already left sect camp for the north route
        g.player.room = "ch4_sect_camp"
        camp_ids = [m.npc.id for m in g.mobs_here()]
        self.assertNotIn("meng_shutong_ch4", camp_ids)
        self.assertNotIn("jiang_wanzhou_ch4", camp_ids)

    def test_old_farewell_save_still_gets_the_parcel(self):
        g = ch4_game(room="ch4_back_cellar")
        for flag in ("ch4_boss_beaten", "ch4_meng_farewell"):
            g.set_flag(flag)
        g.do("北")
        play_fight(g, "yujing_sword")
        self.assertEqual(g.player.inventory["meng_blood_note"], 1)
        self.assertEqual(g.player.inventory["meng_tassel"], 1)

    def test_ch4_curio_trader_sells_rare_gear_and_stat_elixirs(self):
        from wuxia.ui.menus import shop_menu
        g = ch4_game(room="ch4_post_town", money=20000)
        out = texts(g.do("list"))
        self.assertIn("寒玉听雪剑", out)
        self.assertIn("昆仑洗髓玉露", out)
        self.assertIn("[余 1]", out)
        self.assertIn("悟性永久 +1", out)
        self.assertIn("天山明瞳果", out)
        self.assertIn("[余 3]", out)
        self.assertIn("永久命中几率 +3%", out)
        # Buy high-priced weapon (2600), permanent INT elixir (3200, stock 1), and 3x HIT elixir (3000 each, stock 3)
        texts(g.do("买 寒玉听雪剑"))
        self.assertIn("guanwai_sword", g.player.inventory)
        self.assertEqual(FUXUE.items["guanwai_sword"].damage, 47)
        self.assertIn("命中几率 +15%", out)
        self.assertIn("明目凝神丹", out)
        before_int = g.player.attrs["int"]
        texts(g.do("买 昆仑洗髓玉露"))
        # Buying a 2nd INT elixir must be rejected (stock = 1)
        self.assertIn("已经卖光了", texts(g.do("买 昆仑洗髓玉露")))
        texts(g.do("吃 昆仑洗髓玉露"))
        self.assertEqual(g.player.attrs["int"], before_int + 1)

        # Trying to buy 5 HIT elixirs must be rejected (stock = 3); buying 3 works, 4th rejected
        self.assertIn("只剩 3 件", texts(g.do("买 天山明瞳果 5")))
        from wuxia.engine.skills import trait
        base_hit = trait(FUXUE, g.player, "hit")
        texts(g.do("买 天山明瞳果 3"))
        self.assertIn("已经卖光了", texts(g.do("买 天山明瞳果")))
        eat_out = texts(g.do("吃 天山明瞳果"))
        self.assertIn("永久命中几率 +3%", eat_out)
        self.assertAlmostEqual(g.player.traits["hit"], 0.03)
        self.assertIn("命中几率 +3%", texts(g.do("状态")))
        self.assertEqual(g.player.money, 20000 - 2600 - 3200 - 9000)
        # Shop menu shows 已售罄 and no bulk 买 5 for limited elixirs
        trader = next(m for m in g.mobs_here() if m.npc.id == "hanshan_curio_trader")
        menu = shop_menu(g, trader.iid)
        self.assertIn("（已售罄）", menu.body)
        self.assertIn("（余 1）", menu.body)
        texts(g.do("装备 寒玉听雪剑"))
        self.assertAlmostEqual(trait(FUXUE, g.player, "hit"), base_hit + 0.03 + 0.15)
        texts(g.do("买 明目凝神丹"))
        self.assertIn("须在交手时服用", texts(g.do("吃 明目凝神丹")))
        self.assertEqual(g.player.inventory.get("keen_eye_pill"), 1)
        g.player.room = "ch4_frost_woods"
        texts(g.do("杀 寒山悍匪"))
        self.assertIn("明目", texts(g.do("吃 明目凝神丹")))
        self.assertAlmostEqual(trait(FUXUE, g.player, "hit"), base_hit + 0.03 + 0.15 + 0.25)


class FuxueChapter5Test(unittest.TestCase):
    def test_mouse_flip_diplomacy_and_combat_paths(self):
        # Path A: Diplomacy via ch3_mouse_exposed
        g1 = ch5_game(room="ch5_refuge_camp")
        out = texts(g1.do("问 钱老耗 反水"))
        self.assertIn("玉衡亲笔密札", out)
        self.assertIn("yuheng_secret_letter", g1.player.inventory)
        self.assertIn("ch5_mouse_flipped", g1.player.flags)
        texts(g1.do("问 钱老耗 轻功"))
        texts(g1.do("答 1"))
        self.assertIn("zhichi_manual", g1.player.inventory)

        # Path B: Direct fight before asking 反水 -> still grants BOTH letter & zhichi_manual (no softlock)
        g2 = ch5_game(room="ch5_refuge_camp")
        texts(g2.do("杀 钱老耗"))
        play_fight(g2, "yujing_sword")
        self.assertIn("ch5_mouse_flipped", g2.player.flags)
        self.assertIn("yuheng_secret_letter", g2.player.inventory)
        self.assertIn("zhichi_manual", g2.player.inventory)

    def test_ouye_forge_finale_and_god_weapon_choice(self):
        g = ch5_game(room="ch5_refuge_camp")
        texts(g.do("南"))
        self.assertEqual(g.player.room, "ch5_mine_entry")
        play_fight(g, "yujing_sword")
        texts(g.do("南"))
        self.assertEqual(g.player.room, "ch5_lava_vein")
        play_fight(g, "yujing_sword")
        self.assertIn("kill:fire_scorpion", g.player.flags)
        texts(g.do("调查 地火矿脉 采集玄砂"))
        self.assertIn("earthfire_sand", g.player.inventory)

        # Return to Ouye Heng and forge god sword (64 dmg)
        g.player.room = "ch5_refuge_camp"
        texts(g.do("问 欧冶衡 铸神兵"))
        out = texts(g.do("答 1"))
        self.assertIn("霜华神剑", out)
        self.assertIn("god_shuanghua_sword", g.player.inventory)
        self.assertNotIn("cold_meteor_iron", g.player.inventory)
        self.assertNotIn("earthfire_sand", g.player.inventory)
        self.assertIn("sq_forge_god_picked", g.player.flags)
        self.assertEqual(FUXUE.items["god_shuanghua_sword"].damage, 64)
        # Ouye migrated away from Ch 1 forge ruin once ch5_spring is set
        g.player.room = "ch1_forge_ruin"
        self.assertNotIn("ouye_heng", [m.npc.id for m in g.mobs_here()])

    def test_guhong_four_steles_and_taisu_three_volume_merge(self):
        g = ch5_game(room="ch5_lonely_peak")
        self.assertIn("绝壁", texts(g.do("北")))
        texts(g.do("调查 绝壁冰裂 寻径入洞"))
        self.assertIn("ch5_peak_path_open", g.player.flags)
        texts(g.do("北"))
        self.assertEqual(g.player.room, "ch5_ice_cave")
        texts(g.do("问 寒崖守碑人 试炼"))
        texts(g.do("答 1"))
        play_fight(g, "yujing_sword")
        self.assertIn("ch5_cave_passed", g.player.flags)
        texts(g.do("北"))
        self.assertEqual(g.player.room, "ch5_four_steles")
        texts(g.do("调查 石案旧名录 取阅名录"))
        self.assertIn("blood_alliance_list", g.player.inventory)
        self.assertNotIn("sq_guhong_done", g.player.flags)
        texts(g.do("调查 孤鸿四碑 拓印孤鸿照影剑"))
        self.assertIn("guhong_sword_manual", g.player.inventory)
        self.assertIn("sq_guhong_done", g.player.flags)
        # Four steles object vanishes after choosing 1 of 4
        self.assertNotIn("guhong_four_steles", [o.id for o in g.props_here()])

        # Taisu 3-volume merge in ch5_archive_vault
        g.player.room = "ch5_archive_vault"
        texts(g.do("调查 先祖指刻 细读遗刻"))
        texts(g.do("调查 焦柱暗龛 取出古卷"))
        self.assertIn("taisu_vol3", g.player.inventory)
        out = texts(g.do("调查 太素玄石案 合璧三卷残篇"))
        self.assertIn("太素浑天诀全本", out)
        self.assertIn("taisu_complete", g.player.inventory)
        self.assertNotIn("taisu_vol1", g.player.inventory)
        self.assertNotIn("taisu_vol2", g.player.inventory)
        self.assertNotIn("taisu_vol3", g.player.inventory)
        # Reading taisu_complete teaches taisu_force (since basic_force>=85 & int>=22)
        texts(g.do("读 太素浑天诀全本"))
        self.assertGreater(g.player.skills.get("taisu_force", 0), 0)

    def test_rubbing_first_waits_for_the_list_and_rewards_only_once(self):
        for art in ("孤鸿照影剑", "饮雪狂刀", "擎天盘龙棍", "寒江独钓掌"):
            with self.subTest(art=art):
                g = ch5_game(room="ch5_four_steles")
                g.set_flag("ch5_cave_passed")
                g.do(f"调查 孤鸿四碑 拓印{art}")
                self.assertNotIn("sq_guhong_done", g.player.flags)
                self.assertNotIn("blood_alliance_list", g.player.inventory)
                self.assertIn("碑谱已拓", texts(g.do("任务")))
                out = texts(g.do("调查 石案旧名录 取阅名录"))
                self.assertIn("孤峰四碑」完成", out)
                self.assertIn("blood_alliance_list", g.player.inventory)
                self.assertNotIn("孤峰四碑」完成", texts(g.do("调查 石案旧名录 取阅名录")))

        # Before this revision a rubbing alone had already paid the quest reward.
        g = ch5_game(room="ch5_four_steles")
        g.player.flags.extend(["sq_guhong_picked", "sq_guhong_done"])
        g.reload(g.player)
        self.assertNotIn("孤峰四碑」完成", texts(g.do("调查 石案旧名录 取阅名录")))
        self.assertIn("blood_alliance_list", g.player.inventory)

    def test_recent_accounts_and_old_alliance_evidence_on_the_road(self):
        g = ch5_game(room="ch5_poison_hall")
        g.do("西")
        out = play_fight(g, "yujing_sword")
        self.assertIn("淮字十七", out)
        self.assertNotIn("三十年旧案", out)
        self.assertNotIn("blood_alliance_list", g.player.inventory)
        self.assertNotIn("ch5_mouse_flipped", g.player.flags)
        g.player.room = "ch5_refuge_camp"
        g.do("西北")
        read = "调查 天岳会盟榜 细看会盟榜"
        self.assertIn("两岸的苦主", texts(g.do(read)))
        g.player.room = "ch5_four_steles"
        g.do("调查 石案旧名录 取阅名录")
        g.player.room = "ch6_tianyue_road"
        self.assertIn("撤守令", texts(g.do(read)))

    def test_ch5_poison_array_kumu_finale_and_jiang_manual(self):
        g = ch5_game(room="ch5_refuge_camp")
        # Ask Jiang for antidote censer & remember Meng
        texts(g.do("问 姜晚舟 破毒阵"))
        self.assertIn("ch5_antidote_censer", g.player.inventory)
        texts(g.do("问 姜晚舟 孟疏桐"))
        self.assertIn("ch5_meng_remembered", g.player.flags)
        # Flip Mouse Immortal for 2nd Kumu weakness
        texts(g.do("问 钱老耗 反水"))
        self.assertIn("ch5_mouse_flipped", g.player.flags)

        # Go to poison hall -> mechanism room -> smash array
        g.player.room = "ch5_poison_hall"
        texts(g.do("北"))
        self.assertEqual(g.player.room, "ch5_ant_mechanism")
        play_fight(g, "yujing_sword")
        self.assertIn("kill:mechanism_keeper", g.player.flags)
        texts(g.do("调查 蚀骨毒阵机枢 破阵毁枢"))
        self.assertIn("ch5_poison_array_broken", g.player.flags)
        # Guard B in ch5_poison_hall leaves once poison array is broken
        texts(g.do("南"))
        self.assertNotIn("ant_guard_b", [m.npc.id for m in g.mobs_here()])
        play_fight(g, "yujing_sword")

        # Rest up before entering Boss sanctum, then fight Kumu with dual weaknesses
        g.player.hp, g.player.neili = g.player.max_hp, g.player.max_neili
        fight_out = texts(g.do("西")) + play_fight(g, "yujing_sword")
        self.assertIn("蚀骨毒阵机枢", fight_out)
        self.assertIn("玉衡亲笔密札", fight_out)
        self.assertIn("ch5_done", g.player.flags)
        self.assertIn("kumu_confession", g.player.inventory)
        self.assertIn("shigu_manual", g.player.inventory)
        texts(g.do("捡 千机玄蚕衣"))
        self.assertIn("qianji_armor", g.player.inventory)
        self.assertNotIn("fallen_kumu_notes", [o.id for o in g.props_here()])

        # Return to camp -> Jiang gifts 明玉洗髓经 & northwest road to Ch 6 opens!
        g.player.room = "ch5_refuge_camp"
        texts(g.do("问 姜晚舟 明玉洗髓经"))
        self.assertIn("mingyu_manual", g.player.inventory)
        texts(g.do("西北"))
        self.assertEqual(g.player.room, "ch6_tianyue_road")
        self.assertIn("天下会盟", texts(g.do("调查 天岳会盟榜 细看会盟榜")))

    def test_three_sect_peerless_trials_and_dual_weapon_nutao(self):
        cases = [
            ("qixia", "西", "ch5_qx_cliff", "调查 照雪剑碑 悟剑试炼", "沈明渊", "zhaoxue_sword", "yujing_sword"),
            ("zhenhe", "南", "ch5_zh_stele", "调查 怒涛铁碑 碑前悟道", "雷震川", "nutao_art", "yinxue_blade"),
            ("cangming", "东", "ch5_cm_blood_stele", "调查 尘封血碑 劈开血碑", "厉无涯", "dari_palm", "chiyuan_palm"),
        ]
        for sect, direction, room, stele_cmd, master, peerless_id, combat_art in cases:
            g = ch5_game(room="ch5_trial_shrine", sect=sect)
            texts(g.do(direction))
            self.assertEqual(g.player.room, room)
            if sect == "cangming":
                texts(g.do("问 厉无涯 试炼"))
                texts(g.do("答 1"))
            play_fight(g, combat_art)
            texts(g.do(stele_cmd))
            self.assertIn("ch5_sect_trial_done", g.player.flags)
            # Return to shrine and learn peerless art
            g.player.room = "ch5_trial_shrine"
            texts(g.do(f"学 {master} {FUXUE.skills[peerless_id].name} 1"))
            self.assertGreaterEqual(g.player.skills.get(peerless_id, 0), 1)

        # Verify nutao_art has both blade & staff moves and 5 peerless stages
        nutao = FUXUE.skills["nutao_art"]
        self.assertEqual(set(nutao.types), {"blade", "staff", "parry"})
        self.assertIn("blade", {m.type for m in nutao.moves})
        self.assertIn("staff", {m.type for m in nutao.moves})
        self.assertEqual(len(nutao.stages), 5)

    def test_grinding_spots_rare_elites_and_skill_stage_standards(self):
        # Permanent grinding rooms + rare chance=0.3 elites + scaled purses
        self.assertEqual(FUXUE.npcs["hanshan_wolf_king"].chance, 0.3)
        self.assertEqual(FUXUE.npcs["chiyuan_axe_king"].chance, 0.3)
        self.assertEqual(FUXUE.items["hanshan_purse"].money, 260)
        self.assertEqual(FUXUE.items["chiyuan_gold_pouch"].money, 380)
        self.assertFalse(FUXUE.npcs["hanshan_bandit"].aggressive)
        self.assertFalse(FUXUE.npcs["chiyuan_raider"].aggressive)
        # All grade-3 skills have >=4 stages, all grade-4 skills have 5 stages
        for sid, sk in FUXUE.skills.items():
            if sk.grade == 3:
                self.assertGreaterEqual(len(sk.stages), 4, f"{sid} has <4 stages")
            elif sk.grade == 4:
                self.assertEqual(len(sk.stages), 5, f"{sid} has !=5 stages")
        # Every mob-dropped permanent stat elixir (not sold by a vendor) is unique (once per playthrough)
        sold = {iid for n in FUXUE.npcs.values() for iid in n.sells}
        for iid, it in FUXUE.items.items():
            if it.kind == "drug" and (it.attrs or it.traits) and iid not in sold:
                self.assertTrue(it.unique, f"dropped stat elixir {iid} should be unique")


if __name__ == "__main__":
    unittest.main()
