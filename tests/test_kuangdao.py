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
        self.assertNotIn("kuangyi", g.player.effects)

    def test_prologue_to_ch1_and_five_tier_reforging(self):
        g = kd_game(
            skills={"basic_blade": 35, "shaxing_blade": 30, "basic_force": 30, "damo_tuna": 25,
                    "basic_dodge": 30, "basic_parry": 30},
            enabled={"blade": "shaxing_blade", "parry": "shaxing_blade", "force": "damo_tuna"},
            hp=700, max_hp=700, neili=400, max_neili=400,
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
            vars_={"ch6_allies": 3, "xiaxin": 22, "kuangsha": 0},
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

        # 2. Demon Ending (血刃坠无间) — allies must NOT celebrate in epilogue!
        g2 = self._setup_ch6_entry(
            flags=["camp_zhaoyue_block", "camp_qingyan_block", "camp_peibuji_block",
                   "ch6_zhaoyue_done", "ch6_qingyan_done", "ch6_peibuji_done"],
            vars_={"ch6_allies": 0, "xiaxin": 0, "kuangsha": 26},
        )
        g2.player.room = "ch7_dragon_hall"
        g2.set_flag("kill:boss_yanwujiu")
        g2.do("东")
        g2.do("调查 大漠归心石 定局")
        self.assertIn("ending_demon", g2.player.flags)
        g2.do("南")
        g2.do("南")
        self.assertEqual({m.npc.id for m in g2.mobs_here()}, {"npc_epilogue_tie"})
        out = "\n".join(m.text for m in g2.do("聊 铁老怪"))
        self.assertIn("不必再见", out)

        # 3. Broken Blade Ending (断刃折风沙) — without xin_key, kuangsha < 16
        g3 = self._setup_ch6_entry(
            flags=["camp_zhaoyue_ally", "ch6_zhaoyue_done", "ch6_qingyan_done", "ch6_peibuji_done"],
            vars_={"ch6_allies": 1, "xiaxin": 10, "kuangsha": 6},
        )
        g3.remove_item("xin_key")
        g3.player.room = "ch7_dragon_hall"
        g3.set_flag("kill:boss_yanwujiu")
        g3.do("东")
        g3.do("调查 大漠归心石 定局")
        self.assertIn("ending_broken", g3.player.flags)

        # 4. Wanderer Ending (孤刃入苍茫) — has xin_key, balanced xiaxin/kuangsha
        g4 = self._setup_ch6_entry(
            flags=["camp_zhaoyue_ally", "ch6_zhaoyue_done", "ch6_qingyan_done", "ch6_peibuji_done"],
            vars_={"ch6_allies": 1, "xiaxin": 10, "kuangsha": 8},
        )
        g4.player.room = "ch7_dragon_hall"
        g4.set_flag("kill:boss_yanwujiu")
        g4.do("东")
        g4.do("调查 大漠归心石 定局")
        self.assertIn("ending_wanderer", g4.player.flags)


if __name__ == "__main__":
    unittest.main()
