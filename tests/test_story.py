"""Chapter 2 machinery: conditions, staged topics, locks, one-time NPCs, quests, grades, traits."""

import random
import shutil
import tempfile
import unittest
from pathlib import Path

from wuxia.engine import Game, WorldError, combat, load_world
from wuxia.engine.game import quest_log
from wuxia.engine.loader import WORLDS_DIR
from wuxia.engine.skills import need_for, need_points, neili_cap, refresh

from .helpers import WORLD, make_game, mob, texts


def win(g, limit=400):
    combat.on_enter(g, g.mobs_here())
    for _ in range(limit):
        g.tick()
        if not g.fighting:
            break


STRONG = {k: 90 for k in ("basic_sword", "basic_dodge", "basic_parry", "basic_force")}


def disciple(**kw):
    """A well-trained 云岫 disciple who beats everything up to 鬼面."""
    skills = {k: 60 for k in ("basic_sword", "basic_dodge", "basic_parry", "basic_force",
                              "yunxiu_sword", "guiyuan", "tuxue_step")}
    return make_game(sect="yunxiu", weapon="qingfeng_sword", skills=skills,
                     enabled={"sword": "yunxiu_sword", "parry": "yunxiu_sword", "force": "guiyuan",
                              "dodge": "tuxue_step"}, **kw)


class ConditionTest(unittest.TestCase):
    def test_kinds(self):
        g = make_game(inventory={"token": 1}, skills={"basic_sword": 1}, sect="yunxiu", flags=["x"])
        for cond in ["item:token", "sect:yunxiu", "skill:basic_sword", "x", "!y", "!item:yexiao_letter"]:
            self.assertTrue(g.met(cond), cond)
        self.assertFalse(g.check(["x", "y"]))
        g.player.inventory.clear()
        self.assertTrue(g.met("item:token"))      # once had it still counts


class TopicTest(unittest.TestCase):
    def test_master_tells_more_after_joining(self):
        g = make_game(room="main_hall")
        self.assertIn("本派之耻", texts(g.do("问 顾远山 云岫令")))
        self.assertNotIn("ch2_start", g.player.flags)
        self.assertNotIn("密信", g.topics(mob(g, "master")))
        g.player.sect = "yunxiu"
        out = texts(g.do("问 顾远山 云岫令"))
        self.assertIn("另有主使", out)
        self.assertIn("【第二章 · 云岫旧事】", out)
        self.assertIn("ch2_start", g.player.flags)
        self.assertIn("后堂", texts(g.do("问 顾远山 云岫令")))   # a reminder the second time
        self.assertIn("不清楚", texts(g.do("问 顾远山 密信")))     # not before finding it

    def test_asking_sets_a_flag_and_quotes_nest(self):
        g = make_game(room="main_hall", sect="yunxiu", inventory={"yexiao_letter": 1})
        out = texts(g.do("问 顾远山 密信"))
        self.assertIn("ask:master:密信", g.player.flags)
        self.assertIn("『携令至青石镇外破庙", out)                 # inner quotes become 『』

    def test_chat_changes_after_joining(self):
        g = make_game(room="mountain_gate", seed=0)
        before = {texts(g.do("交谈 守山弟子")) for _ in range(20)}
        self.assertTrue(any("来者何人" in t for t in before))
        g.player.sect = "yunxiu"
        after = {texts(g.do("交谈 守山弟子")) for _ in range(20)}
        self.assertFalse(any("来者何人" in t for t in after))
        self.assertTrue(any("同门" in t for t in after))

    def test_answers_follow_the_story(self):
        g = make_game(room="main_hall", sect="yunxiu", flags=["ch2_start", "ch2_letter", "kill:yexiao_spy"],
                      obtained=["token", "yexiao_letter"])
        self.assertIn("伏了法", texts(g.do("问 顾远山 密信")))
        self.assertIn("鬼面上了后山", texts(g.do("问 顾远山 夜枭堂")))
        g.player.inventory["yexiao_token"] = 1
        self.assertIn("【第二章 · 云岫旧事 完】", texts(g.do("问 顾远山 夜枭堂")))
        again = texts(g.do("问 顾远山 夜枭堂"))
        self.assertNotIn("完】", again)                         # the hand-over is not replayed
        self.assertIn("江陵", again)

    def test_stone_wall_speaks_with_its_own_verb(self):
        g = make_game(room="tingsong_cave")
        self.assertIn("石壁遗刻上刻着：「", texts(g.do("交谈 石壁遗刻")))


class LockTest(unittest.TestCase):
    def test_back_room_opens_after_the_master_asks(self):
        g = make_game(room="bandit_camp", skills=dict(STRONG), weapon="iron_sword",
                      inventory={"iron_sword": 1})
        win(g)
        self.assertIn("没什么要找的", texts(g.do("南")))
        self.assertEqual(g.player.room, "bandit_camp")
        self.assertIn("不通", texts(g.do("look")))
        g.set_flag("ch2_start")
        g.do("南")
        self.assertEqual(g.player.room, "bandit_back")
        g.do("捡 密信")
        self.assertIn("yexiao_letter", g.player.obtained)

    def test_found_unique_item_is_not_put_back_on_a_new_game(self):
        g = make_game(obtained=["yexiao_letter"])
        self.assertNotIn("yexiao_letter", g.ground["bandit_back"])

    def test_back_mountain_is_for_disciples(self):
        g = make_game(room="sword_yard")
        self.assertIn("禁地", texts(g.do("西")))
        g.player.sect = "yunxiu"
        g.do("西")
        self.assertEqual(g.player.room, "back_path")


class OnceNpcTest(unittest.TestCase):
    def test_spy_appears_with_the_letter_and_never_returns(self):
        g = disciple(room="ruined_temple", inventory={"qingfeng_sword": 1})
        self.assertEqual([m.npc.id for m in g.mobs_here()], ["beggar"])
        g.set_flag("ch2_letter")
        out = texts(g.do("look"))
        self.assertIn("黑衣人", out)
        combat.on_enter(g, g.mobs_here())
        log = g.do("动手")
        for _ in range(300):
            log += g.tick()
            if not g.fighting:
                break
        self.assertIn("鬼面大人", texts(log))                     # last words
        self.assertIn("kill:yexiao_spy", g.player.flags)
        for _ in range(500):
            g.tick()
        self.assertEqual([m.npc.id for m in g.mobs_here()], ["beggar"])
        g2 = Game(WORLD, g.player, random.Random(0))             # also after reloading
        self.assertNotIn("yexiao_spy", [m.npc.id for m in g2.mobs_here()])


class QuestTest(unittest.TestCase):
    def test_progress_and_news(self):
        g = make_game(room="inn")
        self.assertEqual(g.progress, {"join": 0})
        out = texts(g.do("问 老镖头 山贼"))
        self.assertIn("【记事】从虎头寨寨主手里夺回云岫派的令牌。", out)
        self.assertEqual(g.progress["join"], 1)
        self.assertIn("→从虎头寨寨主手里夺回云岫派的令牌。", quest_log(g))

    def test_a_later_step_counts_for_the_earlier_ones(self):
        g = make_game(sect="yunxiu")                             # joined without ever asking
        self.assertEqual(g.progress["join"], 3)
        self.assertEqual(g.progress["yunxiu_past"], 0)
        self.assertEqual(quest_log(g)[-1], "【拜入云岫】已完成")


class GradeAndTraitTest(unittest.TestCase):
    def test_second_rate_arts_cost_more(self):
        wuxin, yunxiu = WORLD.skills["wuxin_sword"], WORLD.skills["yunxiu_sword"]
        self.assertEqual(WORLD.grades[wuxin.grade].name, "二流")
        self.assertEqual(need_for(WORLD, wuxin, 20), int(need_points(20) * 1.5))
        self.assertEqual(need_for(WORLD, yunxiu, 20), need_points(20))

    def test_stages_unlock_with_level(self):
        g = make_game(skills={"basic_force": 20, "zhihuan": 59}, enabled={"force": "zhihuan"})
        p = g.player
        hp59 = p.max_hp
        p.skills["zhihuan"] = 60                                 # 归去来: hp +15%
        refresh(WORLD, p)
        self.assertGreater(p.max_hp, hp59 * 1.14)
        self.assertEqual(neili_cap(WORLD, p), int((10 * 10 + 60 * 14) * 1.15))

    def test_neili_regen_each_tick(self):
        g = make_game(skills={"zhihuan": 40}, enabled={"force": "zhihuan"}, neili=0, max_neili=100)
        g.tick()
        self.assertEqual(g.player.neili, 4)

    def test_crit_and_absorb_in_combat(self):
        log = []
        for seed in range(10):                                   # a few fights, so both show up
            g = make_game(seed=seed, room="pine_valley", weapon="qingfeng_sword", inventory={"qingfeng_sword": 1},
                          skills={"basic_sword": 60, "wuxin_sword": 60, "basic_force": 60, "zhihuan": 30},
                          enabled={"sword": "wuxin_sword", "force": "zhihuan"}, neili=500, max_neili=500)
            combat.on_enter(g, g.mobs_here())
            for _ in range(100):
                log += g.tick()
                if not g.fighting:
                    break
            self.assertLess(g.player.neili, 500 + 100)
        self.assertIn("正中要害", texts(log))
        self.assertIn("护体真气", texts(log))

    def test_self_perform_heals_restores_and_cleanses(self):
        g = make_game(skills={"zhihuan": 30}, enabled={"force": "zhihuan"}, neili=0, max_neili=200)
        p = g.player
        p.hp, p.stun = 50, 2
        out = texts(g.do("绝招 倦飞知还诀"))
        self.assertIn("倦鸟知还", out)
        self.assertEqual(p.hp, 50 + p.max_hp * 20 // 100)
        self.assertEqual((p.neili, p.stun), (40, 0))
        self.assertIn("再等", texts(g.do("绝招 倦飞知还诀")))


class LoaderStoryCheckTest(unittest.TestCase):
    def test_typos_in_conditions_and_traits_are_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "w"
            shutil.copytree(WORLDS_DIR / "yunxiu", folder)
            rooms = folder / "rooms.toml"
            rooms.write_text(rooms.read_text(encoding="utf-8").replace(
                'need = ["ch2_start"]', 'need = ["ch2_strat"]'), encoding="utf-8")
            npcs = folder / "npcs.toml"
            npcs.write_text(npcs.read_text(encoding="utf-8").replace(
                '{ need = ["sect:yunxiu"], text = "（抱拳行礼）', '{ need = ["sect:yunxui"], text = "（抱拳行礼）'),
                encoding="utf-8")
            skills = folder / "skills.toml"
            skills.write_text(skills.read_text(encoding="utf-8").replace(
                "traits = { crit = 0.1 }", "traits = { critt = 0.1 }"), encoding="utf-8")
            with self.assertRaises(WorldError) as ctx:
                load_world(str(folder))
        problems = "\n".join(ctx.exception.problems)
        self.assertIn("flag 'ch2_strat' is never set", problems)
        self.assertIn("npc gate_disciple talk: unknown sect in condition 'yunxui'", problems)
        self.assertIn("unknown trait 'critt'", problems)


if __name__ == "__main__":
    unittest.main()
