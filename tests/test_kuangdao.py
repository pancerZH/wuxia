"""End-to-end tests for 《大漠狂刀》 (kuangdao): combat mechanics, reforging, open 3-front order,
Chapter 6 dual-camp conflict, and all 4 endings with epilogue consistency."""

from __future__ import annotations

import random
import unittest

from wuxia.engine import Game, combat, load_world, skills
from wuxia.engine.model import Player

KUANGDAO = load_world("kuangdao")


def kd_game(room: str | None = None, *, seed: int = 7, **kw) -> Game:
    w = KUANGDAO
    p = Player(
        name="沈孤烟",
        attrs=kw.pop("attrs", {"str": 22, "con": 22, "dex": 20, "int": 20}),
        hp=kw.pop("hp", 320), max_hp=kw.pop("max_hp", 320),
        neili=kw.pop("neili", 200), max_neili=kw.pop("max_neili", 200),
        room=room or w.start,
        money=kw.pop("money", w.start_money),
        pot=kw.pop("pot", w.start_pot),
        exp=kw.pop("exp", 0),
        inventory=kw.pop("inventory", {i: w.start_items.count(i) for i in set(w.start_items)}),
        flags=kw.pop("flags", []),
        vars=kw.pop("vars", {}),
        skills=kw.pop("skills", {}),
        enabled=kw.pop("enabled", {}),
        weapon=kw.pop("weapon", ""),
        armor=kw.pop("armor", ""),
    )
    for k, v in kw.items():
        setattr(p, k, v)
    g = Game(w, p, rng=random.Random(seed))
    skills.refresh(w, p)
    return g


def fight_to_win(g: Game, target_name: str, max_rounds: int = 80) -> None:
    if not g.fighting:
        g.do(f"杀 {target_name}")
    if g.held:
        g.do(f"杀 {target_name}")
    for _ in range(max_rounds):
        if not g.fighting:
            return
        g.tick()
    raise AssertionError(f"fight with {target_name} did not finish in {max_rounds} rounds")


class KuangdaoWorldTests(unittest.TestCase):
    def test_world_structure_and_invariants(self):
        w = KUANGDAO
        self.assertEqual(w.name, "大漠狂刀")
        self.assertGreaterEqual(len(w.rooms), 100)
        # All rooms reachable from start
        seen, q = {w.start}, [w.start]
        while q:
            r = q.pop()
            for dest in w.rooms[r].exits.values():
                if dest not in seen:
                    seen.add(dest)
                    q.append(dest)
        self.assertEqual(set(w.rooms) - seen, set())
        # Grade 3 skills have 4 stages; Grade 4 skills have 5 stages
        for sid, s in w.skills.items():
            if s.grade == 3:
                self.assertGreaterEqual(len(s.stages), 4, sid)
            elif s.grade == 4:
                self.assertGreaterEqual(len(s.stages), 5, sid)

    def test_kuangyi_on_hit_on_hurt_and_perform_scaling(self):
        # Test Item.on_hit / Item.on_hurt and Perform scale_effect / consume_effect
        g = kd_game(
            room="ch1_dojo",
            skills={"basic_blade": 50, "tuoling_blade": 50, "basic_force": 50, "xuantie_force": 50,
                    "basic_dodge": 40, "basic_parry": 40},
            enabled={"blade": "tuoling_blade", "parry": "tuoling_blade", "force": "xuantie_force"},
            inventory={"kuangdao_2_steady": 1},
            weapon="kuangdao_2_steady",
            hp=1200, max_hp=1200, neili=800, max_neili=800,
            seed=11,
        )
        m = next(x for x in g.mobs.values() if x.room == "ch1_dojo" and x.npc.id == "mob_shazhou_sparrer")
        # Force deterministic hit from mob onto player -> on_hurt should grant kuangyi and/or flaw on mob
        g.player.effects.clear()
        for _ in range(15):
            g.player.hp = g.player.max_hp
            combat.strike(g, m, g.player, hit_bonus=1.0)
            if "kuangyi" in g.player.effects and "flaw" in m.effects:
                break
        self.assertIn("kuangyi", g.player.effects)
        self.assertIn("flaw", m.effects)

        # Perform with scale_effect + consume_effect consumes kuangyi and logs boost
        g.player.effects["kuangyi"] = [4, 4]
        g.fighting = [m.iid]
        m.hp = m.max_hp = 5000
        out = "\n".join(msg.text for msg in g.do("绝招"))
        self.assertIn("尽数引动「狂意」×4", out)
        self.assertLess(g.player.effects.get("kuangyi", [0])[0], 4)

    def test_prologue_to_ch1_and_five_tier_reforging(self):
        g = kd_game(
            skills={"basic_blade": 42, "shaxing_blade": 42, "basic_force": 40, "damo_tuna": 40,
                    "basic_dodge": 38, "basic_parry": 38},
            enabled={"blade": "shaxing_blade", "parry": "shaxing_blade", "force": "damo_tuna"},
            inventory={"dry_ration": 2, "jinchuang": 1, "camel_vest": 1},
            armor="camel_vest",
            hp=900, max_hp=900, neili=450, max_neili=450,
        )
        # Prologue: get blade + clue -> talk masanshu -> beat pursuer -> hearth
        g.do("北")
        g.do("调查 焦木刀架 拔刀")
        self.assertIn("kuangdao_1", g.player.inventory)
        g.do("装备 崩口狂刀")
        g.do("调查 翻倒的书案 查看")
        self.assertIn("blood_list", g.player.inventory)
        g.do("南")
        g.do("南")
        g.do("问 马三叔 突围")
        g.do("南")
        g.do("南")
        fight_to_win(g, "断后追兵")
        g.do("南")
        g.do("调查 残灶灰堆 生火")
        self.assertIn("p0_done", g.player.flags)

        # Ch 1: enter Shazhou, mine ore, forge tier 2 (fierce), beat Heifeng, unlock 3 fronts
        g.do("东")
        self.assertEqual(g.player.room, "ch1_shazhou_gate")
        g.do("东")
        g.do("东")
        g.do("东")
        g.do("东")
        g.do("北")
        fight_to_win(g, "矿洞凶匪")
        g.do("调查 玄沙铁母矿脉 开采")
        self.assertIn("iron_ore_hexi", g.player.inventory)
        # Return to Tie Laoguai first and forge tier 2 before challenging Boss Heifeng
        for cmd in ("南", "西", "西"):
            g.do(cmd)
        self.assertEqual(g.player.room, "ch1_smithy")
        g.do("问 铁老怪 狂刀重铸")
        g.do("答 1")
        self.assertIn("kuangdao_2_fierce", g.player.inventory)
        self.assertNotIn("kuangdao_1", g.player.inventory)
        self.assertEqual(g.player.weapon, "")  # unequipped cleanly on take
        g.do("装备 淬火狂刀")
        self.assertEqual(g.player.weapon, "kuangdao_2_fierce")
        # Now go beat Boss Heifeng with the newly reforged tier-2 Kuangdao!
        g.player.hp = g.player.max_hp
        g.player.neili = g.player.max_neili
        for cmd in ("东", "东", "东"):
            g.do(cmd)
        fight_to_win(g, "黑风煞")
        g.do("调查 劫赃铁匣 翻检")
        for cmd in ("西", "西", "西"):
            g.do(cmd)
        self.assertEqual(g.player.room, "ch1_smithy")
        g.do("问 铁老怪 动身四海")
        self.assertIn("ch1_done", g.player.flags)

        # Test tier 3, 4, 5 progression with regional materials
        g.add_item("meteor_iron")
        g.do("问 铁老怪 狂刀重铸")
        g.do("答 1")
        self.assertIn("kuangdao_3_fierce", g.player.inventory)

        g.add_item("bashu_steel")
        g.do("问 铁老怪 狂刀重铸")
        g.do("答 1")
        self.assertIn("kuangdao_4_fierce", g.player.inventory)

        # Final 5th-tier forge at Chang'an
        g.player.vars["foes_slain"] = 3
        g.add_item("star_iron")
        g.player.room = "ch5_forge_yard"
        g.do("问 铁老怪 终铸大漠狂刀")
        g.do("答 1")
        self.assertIn("kuangdao_5_fierce", g.player.inventory)
        g.do("装备 大漠狂刀")
        self.assertEqual(g.player.weapon, "kuangdao_5_fierce")

    def test_open_three_front_dynamic_echo(self):
        # Play Xiyu first -> foes_slain becomes 1 -> Bashu hall spawns mob_song_guest & alerted dialogue
        g = kd_game(
            room="ch1_crossroad",
            flags=["ch1_done", "ch1_forged_2"],
            skills={"basic_blade": 95, "liesha_blade": 90, "basic_force": 90, "qingyang_force": 85,
                    "basic_dodge": 85, "yanyu_step": 80, "basic_parry": 85},
            enabled={"blade": "liesha_blade", "parry": "liesha_blade", "force": "qingyang_force", "dodge": "yanyu_step"},
            inventory={"kuangdao_4_fierce": 1},
            weapon="kuangdao_4_fierce",
            hp=2600, max_hp=2600, neili=1800, max_neili=1800,
        )
        # Go to Xiyu first
        g.do("西北")
        self.assertEqual(g.player.room, "ch2_zhisha_gate")
        g.player.room = "ch2_wolf_hall"
        g.do("问 赫连铮 血仇")
        fight_to_win(g, "赫连铮")
        self.assertEqual(g.player.vars.get("foes_slain"), 1)
        self.assertIn("scroll_sand", g.player.inventory)
        self.assertIn("meteor_iron", g.player.inventory)

        # Now visit Bashu main hall: mob_song_guest MUST be present because foes_slain >= 1!
        g.player.room = "ch3_main_hall"
        present_ids = {m.npc.id for m in g.mobs_here()}
        self.assertIn("mob_song_guest", present_ids)
        self.assertIn("boss_guchenzhou", present_ids)

        # Flip table on Gu Chenzhou and reclaim family blade art 《裂沙七叠刀》
        g.do("问 顾沉舟 算血账")
        g.do("答 1")
        fight_to_win(g, "顾沉舟")
        self.assertEqual(g.player.vars.get("foes_slain"), 2)
        self.assertIn("book_liesha_blade", g.player.inventory)
        self.assertIn("scroll_peak", g.player.inventory)

    def _setup_ch6_entry(self, flags: list[str], vars_: dict[str, int]) -> Game:
        return kd_game(
            room="ch6_post",
            flags=["ch1_done", "ch2_done", "ch3_done", "ch4_done", "ch5_mochen_done",
                   "event:ev_enter_yumen", *flags],
            vars={"foes_slain": 3, **vars_},
            skills={"basic_blade": 120, "tianfeng_blade": 120, "basic_force": 120, "guyan_force": 120,
                    "basic_dodge": 120, "zhufeng_step": 120, "basic_parry": 120},
            enabled={"blade": "tianfeng_blade", "parry": "tianfeng_blade", "force": "guyan_force", "dodge": "zhufeng_step"},
            inventory={"kuangdao_5_fierce": 1, "tianfeng_cloak": 1, "xin_key": 1, "qingyan_letter": 1},
            weapon="kuangdao_5_fierce",
            armor="tianfeng_cloak",
            hp=4200, max_hp=4200, neili=3200, max_neili=3200,
        )

    def test_ch6_dual_camp_all_allies(self):
        g = self._setup_ch6_entry(
            flags=["ch2_saved_herders", "ch3_spared_disciples", "ch4_honorable_duel", "ch5_saved_market"],
            vars_={"favor_zhaoyue": 5, "favor_qingyan": 6, "favor_peibuji": 7, "xiaxin": 22, "kuangsha": 0},
        )
        g.do("北")  # ch6_gorge_approach -> assigns camps
        self.assertEqual(g.player.vars.get("ch6_allies"), 3)
        self.assertEqual(g.player.vars.get("ch6_blockers", 0), 0)
        out = "\n".join(m.text for m in g.do("北"))  # ch6_gorge_gate -> all-ally clash event
        self.assertIn("群雄同赴", out)
        present_ids = {m.npc.id for m in g.mobs_here()}
        self.assertEqual(present_ids, {"npc_ally_zhaoyue", "npc_ally_qingyan", "npc_ally_peibuji"})
        # North exit immediately unlocked, and allies clear snowfield ambush
        g.do("北")
        self.assertEqual(g.player.room, "ch6_snow_field")
        self.assertIn("ch6_ambush_cleared_by_allies", g.player.flags)
        g.do("北")
        self.assertEqual(g.player.room, "ch6_stone_arch")

    def test_ch6_dual_camp_mixed_conflict_2_allies_1_blocker(self):
        # Saved herders + honorable duel + saved market, BUT massacred Bashu sect -> Qingyan blocks, 2 allies defend!
        g = self._setup_ch6_entry(
            flags=["ch2_saved_herders", "ch3_massacred_sect", "ch4_honorable_duel", "ch5_saved_market"],
            vars_={"favor_zhaoyue": 5, "favor_qingyan": -2, "favor_peibuji": 7, "xiaxin": 14, "kuangsha": 8},
        )
        g.do("北")
        self.assertEqual(g.player.vars.get("ch6_allies"), 2)
        self.assertEqual(g.player.vars.get("ch6_blockers"), 1)
        out = "\n".join(m.text for m in g.do("北"))
        self.assertIn("峡口裂阵", out)
        present_ids = {m.npc.id for m in g.mobs_here()}
        self.assertEqual(present_ids, {"npc_ally_zhaoyue", "npc_ally_peibuji", "npc_block_qingyan"})
        # North exit is blocked until Qingyan is resolved
        g.do("北")
        self.assertEqual(g.player.room, "ch6_gorge_gate")
        # Resolve Qingyan cleanly by sparring (choice 1)
        g.do("问 顾清晏 拦路")
        g.do("答 1")
        fight_to_win(g, "顾清晏")
        self.assertIn("ch6_qingyan_done", g.player.flags)
        g.do("北")
        self.assertEqual(g.player.room, "ch6_snow_field")

    def test_ch6_dual_camp_all_blockers(self):
        g = self._setup_ch6_entry(
            flags=["ch2_abandoned_herders", "ch3_massacred_sect", "ch4_poisoned_lu", "ch5_ignored_market"],
            vars_={"favor_zhaoyue": -3, "favor_qingyan": -5, "favor_peibuji": -5, "xiaxin": 0, "kuangsha": 28},
        )
        g.do("北")
        self.assertEqual(g.player.vars.get("ch6_allies", 0), 0)
        self.assertEqual(g.player.vars.get("ch6_blockers"), 3)
        out = "\n".join(m.text for m in g.do("北"))
        self.assertIn("众叛亲离", out)
        # Must beat all 3 blockers before advancing
        for name in ("照月", "顾清晏", "裴不羁"):
            g.do(f"问 {name} 拦路")
            g.do("答 2")
            fight_to_win(g, name)
        g.do("北")
        self.assertEqual(g.player.room, "ch6_snow_field")
        # No allies -> ambush mob is present!
        self.assertIn("mob_gorge_ambush", {m.npc.id for m in g.mobs_here()})

    def test_all_four_endings_and_epilogue_consistency(self):
        # 1. True Hero Ending (狂刀镇大漠)
        g1 = self._setup_ch6_entry(
            flags=["ch2_saved_herders", "ch3_spared_disciples", "ch4_honorable_duel", "ch5_saved_market",
                   "camp_zhaoyue_ally", "camp_qingyan_ally", "camp_peibuji_ally",
                   "ch6_zhaoyue_done", "ch6_qingyan_done", "ch6_peibuji_done"],
            vars_={"ch6_allies": 3, "ch6_blockers": 0, "xiaxin": 22, "kuangsha": 0},
        )
        g1.player.room = "ch7_dragon_hall"
        g1.do("问 燕无咎 终局清算")
        g1.do("答 1")
        fight_to_win(g1, "燕无咎")
        g1.do("东")
        g1.do("调查 大漠归心石 定局")
        self.assertIn("ending_hero", g1.player.flags)
        g1.do("南")
        g1.do("南")
        self.assertEqual({m.npc.id for m in g1.mobs_here()},
                         {"npc_epilogue_tie", "npc_epilogue_zhaoyue", "npc_epilogue_qingyan", "npc_epilogue_peibuji"})
        # Epilogue talks must NEVER leak wanderer lines under ending_hero
        for name in ("铁老怪", "阿史那·照月", "顾清晏", "裴不羁"):
            for _ in range(15):
                out = "\n".join(m.text for m in g1.do(f"聊 {name}"))
                for bad in ("独行天涯", "山水有逢", "孤刃入苍茫", "留着一盏"):
                    self.assertNotIn(bad, out)

        # 2. Demon Ending (血刃坠无间) — allies must NOT celebrate; frightened keeper appears!
        g2 = self._setup_ch6_entry(
            flags=["camp_zhaoyue_block", "camp_qingyan_block", "camp_peibuji_block",
                   "ch6_zhaoyue_done", "ch6_qingyan_done", "ch6_peibuji_done"],
            vars_={"ch6_allies": 0, "ch6_blockers": 3, "xiaxin": 0, "kuangsha": 26},
        )
        g2.player.room = "ch7_dragon_hall"
        g2.set_flag("kill:boss_yanwujiu")
        g2.do("东")
        g2.do("调查 大漠归心石 定局")
        self.assertIn("ending_demon", g2.player.flags)
        g2.do("南")
        g2.do("南")
        self.assertEqual({m.npc.id for m in g2.mobs_here()}, {"npc_epilogue_tie", "npc_epilogue_keeper"})
        for _ in range(15):
            out = "\n".join(m.text for m in g2.do("聊 铁老怪"))
            self.assertIn("不必再见", out)
        keeper_out = "\n".join(m.text for m in g2.do("聊 酒肆掌柜"))
        self.assertIn("魔尊饶命", keeper_out)

        # 3. Broken Blade Ending (断刃折风沙) — without xin_key, kuangsha < 16 -> swaps blade for kuangdao_broken
        g3 = self._setup_ch6_entry(
            flags=["camp_zhaoyue_ally", "ch6_zhaoyue_done", "ch6_qingyan_done", "ch6_peibuji_done"],
            vars_={"ch6_allies": 1, "ch6_blockers": 2, "xiaxin": 10, "kuangsha": 6},
        )
        g3.remove_item("xin_key")
        g3.player.room = "ch7_dragon_hall"
        g3.set_flag("kill:boss_yanwujiu")
        g3.do("东")
        g3.do("调查 大漠归心石 定局")
        self.assertIn("ending_broken", g3.player.flags)
        self.assertIn("kuangdao_broken", g3.player.inventory)
        self.assertNotIn("kuangdao_5_fierce", g3.player.inventory)

        # 4. Wanderer Ending (孤刃入苍茫) — 2 allies + 1 blocker with high xiaxin lands on wanderer (not hero!)
        g4 = self._setup_ch6_entry(
            flags=["camp_zhaoyue_ally", "camp_qingyan_ally", "camp_peibuji_block",
                   "ch6_zhaoyue_done", "ch6_qingyan_done", "ch6_peibuji_done"],
            vars_={"ch6_allies": 2, "ch6_blockers": 1, "xiaxin": 24, "kuangsha": 6},
        )
        g4.player.room = "ch7_dragon_hall"
        g4.set_flag("kill:boss_yanwujiu")
        g4.do("东")
        g4.do("调查 大漠归心石 定局")
        self.assertIn("ending_wanderer", g4.player.flags)

    def test_teachers_have_skills_and_learn_reaches_ultimate_tier(self):
        w = KUANGDAO
        # Every taught skill must have positive level on its teacher NPC
        for nid, npc in w.npcs.items():
            for sid in npc.teaches:
                self.assertGreater(npc.skills.get(sid, 0), 0, f"{nid} missing skill level for {sid}")
        self.assertLessEqual(w.npcs["npc_xiyu_master"].price, 5)

        # Ch1 teacher learns basic_blade
        g = kd_game(room="ch1_smithy", exp=5000, pot=500, money=200)
        g.player.jing = g.player.max_jing
        g.do("学 基本刀法 1")
        self.assertGreater(g.player.skills.get("basic_blade", 0), 0)

        # Xiyu master teaches xiyu_leg at reasonable price (3 silver)
        g.player.room = "ch2_tavern"
        g.player.exp = 30000
        skills.refresh(w, g.player)
        g.player.jing = g.player.max_jing
        money_before = g.player.money
        g.do("学 胡旋断沙腿 1")
        self.assertGreater(g.player.skills.get("xiyu_leg", 0), 0)
        self.assertEqual(money_before - g.player.money, 3)

        # Ch5 and Ch6 Tie Laoguai teach basic skills up to 95 / 115 so ultimate books (need >=80) are readable!
        g.player.room = "ch5_forge_yard"
        g.player.exp = 100000
        g.player.pot = 5000
        skills.refresh(w, g.player)
        g.player.skills["basic_blade"] = 79
        for _ in range(5):
            g.player.jing = g.player.max_jing
            g.do("学 基本刀法 50")
            if g.player.skills["basic_blade"] >= 80:
                break
        self.assertGreaterEqual(g.player.skills["basic_blade"], 80)

        g.player.room = "ch6_post"
        g.player.skills["basic_force"] = 95
        for _ in range(5):
            g.player.jing = g.player.max_jing
            g.do("学 基本内功 50")
            if g.player.skills["basic_force"] > 95:
                break
        self.assertGreater(g.player.skills["basic_force"], 95)

    def test_all_four_moral_choices_non_repeatable(self):
        # 1. ch2_sand_pass: abandoning herders removes prop and sets ch2_pass_decided
        g1 = kd_game(room="ch2_sand_pass")
        g1.do("调查 被押牧民的绳索 决断")
        g1.do("答 2")
        self.assertIn("ch2_abandoned_herders", g1.player.flags)
        self.assertIn("ch2_pass_decided", g1.player.flags)
        self.assertEqual(g1.props_here(), [])

        # 2. ch3_back_bamboo: massacring sect removes npc_qingyan_aftermath and sets ch3_bamboo_decided
        g2 = kd_game(room="ch3_back_bamboo", flags=["kill:boss_guchenzhou"])
        g2.do("问 顾清晏 决断")
        g2.do("答 2")
        self.assertIn("ch3_massacred_sect", g2.player.flags)
        self.assertIn("ch3_bamboo_decided", g2.player.flags)
        self.assertEqual(g2.mobs_here(), [])

        # 3. ch4_cold_cave: poisoning spring removes prop, sets ch4_spring_decided, does NOT leave cold_toxin in bag
        g3 = kd_game(room="ch4_cold_cave")
        g3.do("调查 幽蓝寒泉眼 决断")
        g3.do("答 2")
        self.assertIn("ch4_poisoned_lu", g3.player.flags)
        self.assertIn("ch4_spring_decided", g3.player.flags)
        self.assertNotIn("cold_toxin", g3.player.inventory)
        self.assertEqual(g3.props_here(), [])

        # 4. ch5_burning_street: ignoring market removes prop and sets ch5_fire_decided
        g4 = kd_game(room="ch5_burning_street")
        g4.do("调查 火街逃难百姓 决断")
        g4.do("答 2")
        self.assertIn("ch5_ignored_market", g4.player.flags)
        self.assertIn("ch5_fire_decided", g4.player.flags)
        self.assertEqual(g4.props_here(), [])

        # Honorable Lu Cangming win without ever visiting cold cave auto-sets ch4_honorable_duel & ch4_spring_decided
        g5 = kd_game(
            room="ch4_tide_platform",
            skills={"basic_blade": 110, "tianfeng_blade": 110, "basic_force": 110, "guyan_force": 110,
                    "basic_dodge": 110, "zhufeng_step": 110, "basic_parry": 110},
            enabled={"blade": "tianfeng_blade", "parry": "tianfeng_blade", "force": "guyan_force", "dodge": "zhufeng_step"},
            inventory={"kuangdao_5_fierce": 1, "tianfeng_cloak": 1},
            weapon="kuangdao_5_fierce", armor="tianfeng_cloak",
            hp=4200, max_hp=4200, neili=3000, max_neili=3000,
        )
        fight_to_win(g5, "陆沧溟")
        self.assertIn("ch4_honorable_duel", g5.player.flags)
        self.assertIn("ch4_spring_decided", g5.player.flags)
        g5.player.room = "ch4_cold_cave"
        self.assertEqual(g5.props_here(), [])

    def test_structural_fixes_locks_quests_names_and_ch6_forging(self):
        # q_ch1_hexi does not start before p0_done
        g = kd_game(room="p0_courtyard")
        self.assertNotIn("q_ch1_hexi", g.quest_progress())
        g.set_flag("p0_done")
        self.assertIn("q_ch1_hexi", g.quest_progress())

        # ch3_sect_gate east backdoor is locked until kill:boss_guchenzhou
        g.player.room = "ch3_sect_gate"
        g.do("东")
        self.assertEqual(g.player.room, "ch3_sect_gate")
        g.set_flag("kill:boss_guchenzhou")
        g.do("东")
        self.assertEqual(g.player.room, "ch3_cliff_path")
        g.do("西")
        self.assertEqual(g.player.room, "ch3_sect_gate")

        # No spaces in any NPC name; CLI ask works with full name 阿史那·照月
        for nid, npc in KUANGDAO.npcs.items():
            self.assertNotIn(" ", npc.name, nid)
        g.player.room = "ch2_beacon"
        out = "\n".join(m.text for m in g.do("问 阿史那·照月 孤烟庄"))
        self.assertIn("阿史那部族", out)

        # npc_tie_ch6 topic renamed and upgrades from tier 2 Kuangdao cleanly
        g6 = kd_game(room="ch6_post", inventory={"kuangdao_2_swift": 1, "star_iron": 1})
        g6.do("问 铁老怪 终铸大漠狂刀")
        g6.do("答 1")
        self.assertIn("kuangdao_5_swift", g6.player.inventory)
        self.assertNotIn("kuangdao_2_swift", g6.player.inventory)

        # q_ch3_bashu waits for ch3_bamboo_decided (not just ch3_done)
        gq = kd_game(room="ch3_main_hall", flags=["ch1_done", "ch3_qingyan_met", "ch3_found_ledger", "ch3_done"])
        self.assertLess(gq.quest_progress()["q_ch3_bashu"], 3)
        gq.set_flag("ch3_bamboo_decided")
        self.assertEqual(gq.quest_progress()["q_ch3_bashu"], 3)

    def test_ch6_spared_vs_ruthless_and_post_clash_dialogue(self):
        # 1. Spared Qingyan -> spared event text, post-clash ally talk, reconciliation in epilogue tavern!
        g = self._setup_ch6_entry(
            flags=["ch2_saved_herders", "ch3_massacred_sect", "ch4_honorable_duel", "ch5_saved_market"],
            vars_={"favor_zhaoyue": 5, "favor_qingyan": -2, "favor_peibuji": 7, "xiaxin": 16, "kuangsha": 8},
        )
        g.do("北")  # ch6_gorge_approach
        g.do("北")  # ch6_gorge_gate
        # Before resolving Qingyan, Zhaoyue calls out Qingyan specifically
        for _ in range(8):
            out = "\n".join(m.text for m in g.do("聊 阿史那·照月"))
            self.assertIn("顾姑娘", out)
        # Spare Qingyan (reply 1)
        g.do("问 顾清晏 拦路")
        g.do("答 1")
        self.assertIn("ch6_spared_qingyan", g.player.flags)
        g.do("杀 顾清晏")
        logs = []
        for _ in range(80):
            if not g.fighting:
                break
            logs.extend(m.text for m in g.tick())
        self.assertIn("明明可以伤我性命却收了手", "\n".join(logs))
        # After resolving, allies no longer yell at empty air
        for _ in range(10):
            out = "\n".join(m.text for m in g.do("聊 阿史那·照月"))
            self.assertIn("峡口风雪已定", out)
        # Complete ending_wanderer and check epilogue tavern has spared Qingyan!
        g.set_flag("kill:boss_yanwujiu")
        g.set_flag("ch7_yan_dead")
        g.player.room = "ch7_ending_cliff"
        g.do("调查 大漠归心石 定局")
        self.assertIn("ending_wanderer", g.player.flags)
        # No epilogue clones back in Ch 6
        g.player.room = "ch6_post"
        self.assertNotIn("npc_tie_ch6", {m.npc.id for m in g.mobs_here()})
        g.player.room = "ch6_gorge_gate"
        self.assertEqual(g.mobs_here(), [])
        # Spared Qingyan reconciles in tavern!
        g.player.room = "ch7_yumen_tavern"
        ids = {m.npc.id for m in g.mobs_here()}
        self.assertIn("npc_epilogue_qingyan_spared", ids)
        self.assertNotIn("npc_epilogue_qingyan", ids)

        # 2. Ruthless Qingyan -> ruthless event text and NO spared reconciliation in tavern
        g2 = self._setup_ch6_entry(
            flags=["ch2_saved_herders", "ch3_massacred_sect", "ch4_honorable_duel", "ch5_saved_market"],
            vars_={"favor_zhaoyue": 5, "favor_qingyan": -2, "favor_peibuji": 7, "xiaxin": 16, "kuangsha": 8},
        )
        g2.do("北")
        g2.do("北")
        g2.do("问 顾清晏 拦路")
        g2.do("答 2")
        self.assertNotIn("ch6_spared_qingyan", g2.player.flags)
        g2.do("杀 顾清晏")
        logs2 = []
        for _ in range(80):
            if not g2.fighting:
                break
            logs2.extend(m.text for m in g2.tick())
        self.assertIn("含恨目送", "\n".join(logs2))
        g2.set_flag("ending_wanderer")
        g2.player.room = "ch7_yumen_tavern"
        self.assertNotIn("npc_epilogue_qingyan_spared", {m.npc.id for m in g2.mobs_here()})

        # 3. Peibuji blocker with ch4_poisoned_lu + ch5_saved_market must NOT accuse player of ignoring market
        g3 = self._setup_ch6_entry(
            flags=["ch2_saved_herders", "ch3_spared_disciples", "ch4_poisoned_lu", "ch5_saved_market"],
            vars_={"favor_zhaoyue": 5, "favor_qingyan": 6, "favor_peibuji": -2, "xiaxin": 18, "kuangsha": 6},
        )
        g3.do("北")
        g3.do("北")
        for _ in range(10):
            out = "\n".join(m.text for m in g3.do("聊 裴不羁"))
            self.assertIn("暗泉下毒", out)
            self.assertNotIn("长安火街", out)

    def test_foes_slain_1_vs_2_and_dark_path_and_prose_invariants(self):
        # foes_slain == 1 vs >= 2 on boss_helian & boss_lucangming
        g1 = kd_game(room="ch2_wolf_hall", flags=["kill:boss_lucangming"], vars={"foes_slain": 1})
        for _ in range(10):
            out = "\n".join(m.text for m in g1.do("聊 赫连铮"))
            self.assertIn("陆沧溟", out)
            self.assertNotIn("两个蠢货", out)

        g2 = kd_game(room="ch4_tide_platform", flags=["kill:boss_helian"], vars={"foes_slain": 1})
        for _ in range(10):
            out = "\n".join(m.text for m in g2.do("聊 陆沧溟"))
            self.assertIn("赫连铮", out)
            self.assertNotIn("两个蠢货", out)

        g2.player.vars["foes_slain"] = 2
        out2 = "\n".join(m.text for m in g2.do("聊 陆沧溟"))
        self.assertIn("两个蠢货", out2)

        # Dark path xin_stele merge variant & demon boss_yanwujiu reply
        gd = kd_game(
            room="ch6_blade_wall",
            flags=["ch6_paid_respects"],
            vars={"kuangsha": 20},
            inventory={"scroll_sand": 1, "scroll_peak": 1, "scroll_tide": 1, "scroll_wind": 1},
        )
        out_stele = "\n".join(m.text for m in gd.do("调查 孤烟残壁 参悟合谱"))
        self.assertIn("冷笑拂去", out_stele)
        self.assertIn("book_tianfeng_blade", gd.player.inventory)

        gd.player.room = "ch7_dragon_hall"
        out_yan = "\n".join(m.text for m in gd.do("问 燕无咎 终局清算"))
        self.assertIn("祭我魔刀", out_yan)

        # Global invariants: conditional talk fallbacks, dodge periods, persistent boss weak effects
        w = KUANGDAO
        for nid, npc in w.npcs.items():
            if any(t.need for t in npc.talk):
                for t in npc.talk:
                    self.assertTrue(t.need, f"{nid} has unguarded fallback talk: {t.text}")
        for sid, s in w.skills.items():
            if s.dodge_text:
                self.assertTrue(s.dodge_text.endswith("。"), f"{sid} dodge_text missing period")
        self.assertEqual(w.npcs["boss_yanwujiu"].hp, 5200)
        self.assertEqual(w.effects["orders_broken"].rounds, 999)
        self.assertEqual(w.effects["yan_letter_exposed"].rounds, 999)


if __name__ == "__main__":
    unittest.main()
