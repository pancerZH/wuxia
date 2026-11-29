import asyncio
import tempfile
import unittest
from pathlib import Path

from textual import events
from textual.widgets import Button, Input

from wuxia.engine import new_player
from wuxia.engine.save import load_player, save_player
from wuxia.ui import menus
from wuxia.ui.app import AUTOSAVE_TICKS, WuxiaApp
from wuxia.ui.screens import CreateScreen, MenuScreen
from wuxia.ui.widgets import LogView, RoomView

from .helpers import ATTRS, WORLD

SIZE = (120, 36)


def find_link(app, action: str) -> tuple[int, int] | None:
    """Screen coordinates of the first cell whose click action is `action`."""
    width, height = app.size
    for y in range(height):
        for x in range(width):
            if app.screen.get_style_at(x, y).meta.get("@click") == action:
                return x, y
    return None


async def until(pilot, condition, tries: int = 50) -> bool:
    """Let the app run until `condition()` holds (menus redraw through several callbacks)."""
    for _ in range(tries):
        if condition():
            return True
        await pilot.pause()
    return condition()


def button(screen, label: str) -> Button:
    return next(b for b in screen.query(Button) if str(b.label) == label)


class UITest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        asyncio.get_running_loop().set_debug(False)   # debug mode makes pilot tests ~6x slower
        self.tmp = tempfile.TemporaryDirectory()
        self.save = Path(self.tmp.name) / "test.save.json"

    async def asyncTearDown(self):
        self.tmp.cleanup()

    def app(self, room: str = "inn", **player) -> WuxiaApp:
        p = new_player(WORLD, "测试", ATTRS)
        p.room = room
        for k, v in player.items():
            setattr(p, k, v)
        save_player(p, self.save)
        return WuxiaApp(WORLD, self.save, tick=None)

    async def test_create_character(self):
        app = WuxiaApp(WORLD, self.save, new=True, tick=None)
        async with app.run_test(size=SIZE) as pilot:
            self.assertIsInstance(app.screen, CreateScreen)
            app.screen.query_one("#name", Input).value = "萧逸"
            await pilot.click("#start")
            await pilot.pause()
            self.assertEqual(app.game.player.name, "萧逸")
            self.assertEqual(app.query_one(RoomView).border_title, "醉月客栈 · 青石镇")
            self.assertEqual(load_player(self.save).name, "萧逸")      # saved right away

    async def test_click_exit_moves(self):
        app = self.app()
        async with app.run_test(size=SIZE) as pilot:
            pos = find_link(app, "app.cmd('go east')")
            self.assertIsNotNone(pos)
            await pilot.click(offset=pos)
            await pilot.pause()
            self.assertEqual(app.game.player.room, "street_w")
            self.assertIn("青石街", str(app.query_one(RoomView).border_title))

    async def test_typed_command(self):
        app = self.app()
        async with app.run_test(size=SIZE) as pilot:
            app.query_one("#cmd", Input).value = "东"
            await pilot.press("enter")
            self.assertEqual(app.game.player.room, "street_w")
            self.assertEqual(app.query_one("#cmd", Input).value, "")

    async def test_npc_menu_learn_by_clicking(self):
        app = self.app(room="wuguan")
        async with app.run_test(size=SIZE) as pilot:
            await pilot.click(offset=find_link(app, "app.npc('coach#1')"))
            await pilot.pause()
            self.assertIsInstance(app.screen, MenuScreen)
            await pilot.click(button(app.screen, "学艺…"))
            await pilot.pause()
            pos = find_link(app, "screen.run('learn coach#1 basic_sword 10')")
            self.assertIsNotNone(pos)
            await pilot.click(offset=pos)
            await pilot.pause()
            self.assertGreater(app.game.player.skills["basic_sword"], 0)
            self.assertIn("请教", str(app.screen.query_one("#menu-feedback").content))
            await pilot.press("escape", "escape")
            self.assertNotIsInstance(app.screen, MenuScreen)

    async def test_ask_topic_answers_in_the_menu(self):
        app = self.app(room="wuguan")
        async with app.run_test(size=SIZE) as pilot:
            await pilot.click(offset=find_link(app, "app.npc('coach#1')"))
            await pilot.pause()
            await pilot.click(button(app.screen, "打听…"))
            await pilot.pause()
            await pilot.click(button(app.screen, "问「学武」"))
            await pilot.pause()
            feedback = str(app.screen.query_one("#menu-feedback").content)
            self.assertIn("王教头说道", feedback)
            await pilot.click(button(app.screen, "问「学武」"))   # asking again adds another reply
            await pilot.pause()
            self.assertEqual(str(app.screen.query_one("#menu-feedback").content).count("王教头说道"), 2)
            await pilot.click(button(app.screen, "学艺…"))
            await pilot.pause()
            self.assertIsNotNone(find_link(app, "screen.run('learn coach#1 basic_sword 1')"))

    async def test_replies_are_buttons_in_the_ask_menu(self):
        flags = ["ch3_done", "ch4_messenger", "ch4_gate", "ch4_abbot", "ch4_lamp_a", "ch4_lamp_b"]
        app = self.app(room="dj_gate", sect="yunxiu", flags=flags)
        async with app.run_test(size=SIZE) as pilot:
            await pilot.click(offset=find_link(app, "app.npc('zhike#1')"))
            await pilot.pause()
            await pilot.click(button(app.screen, "打听…"))
            await pilot.pause()
            await pilot.click(button(app.screen, "问「灯」"))
            self.assertTrue(await until(pilot, lambda: any(
                str(b.label) == "答「你妹妹现在在哪里？」" for b in app.screen.query(Button))))
            await pilot.click(button(app.screen, "答「你妹妹现在在哪里？」"))
            self.assertTrue(await until(pilot, lambda: any(
                str(b.label) == "答「你走吧，去救你妹妹。」" for b in app.screen.query(Button))))
            self.assertIn("梅花", str(app.screen.query_one("#menu-feedback").content))
            await pilot.click(button(app.screen, "答「你走吧，去救你妹妹。」"))
            # he left: the ask menu closes, and so does his own menu underneath
            self.assertTrue(await until(pilot, lambda: not isinstance(app.screen, MenuScreen)))
            self.assertIn("xiao_feather", app.game.player.inventory)
            self.assertIn("再没有回头", "\n".join(str(c.content) for c in app.query_one(LogView).children))

    async def test_close_button_stays_visible_in_a_small_window(self):
        app = self.app(room="wuguan", exp=100000, pot=10000, money=10000)
        async with app.run_test(size=(80, 20)) as pilot:
            app.action_npc("coach#1")
            await pilot.pause()
            await pilot.click(button(app.screen, "学艺…"))
            await pilot.pause()
            learn_screen = app.screen

            def body():
                return learn_screen.query_one("#menu-scroll")

            learn_screen.action_run("learn basic_parry 10")
            # once the reply crowds the body it scrolls; scroll it to the bottom like a player would
            self.assertTrue(await until(pilot, lambda: body().max_scroll_y > 0 and learn_screen.restore_y is None))
            body().scroll_end(animate=False)
            self.assertTrue(await until(pilot, lambda: body().scroll_y > 0))
            for skill in ["basic_blade", "basic_unarmed"] * 4:
                learn_screen.action_run(f"learn {skill} 10")
                await pilot.pause()
            self.assertTrue(await until(pilot, lambda: learn_screen.restore_y is None))
            self.assertGreater(body().scroll_y, 0)              # kept, not reset to the top
            close = button(app.screen, "关闭")
            x, y = close.region.center
            self.assertIs(app.screen.get_widget_at(x, y)[0], close)
            await pilot.click(close)
            await pilot.pause()
            self.assertIsNot(app.screen, learn_screen)

    async def test_pick_up_and_equip(self):
        app = self.app(room="wuguan")
        async with app.run_test(size=SIZE) as pilot:
            await pilot.click(offset=find_link(app, "app.ground('bamboo_sword')"))
            await pilot.pause()
            await pilot.click(button(app.screen, "捡起来"))
            await pilot.pause()
            self.assertIn("bamboo_sword", app.game.player.inventory)
            await pilot.click(offset=find_link(app, "app.item('bamboo_sword')"))
            await pilot.pause()
            await pilot.click(button(app.screen, "装备"))
            await pilot.pause()
            self.assertEqual(app.game.player.weapon, "bamboo_sword")

    async def test_combat_buttons_and_pause(self):
        app = self.app(room="wild_road")
        async with app.run_test(size=SIZE) as pilot:
            app.action_cmd("go west")
            await pilot.pause()
            self.assertTrue(app.game.fighting)
            self.assertTrue(app.query_one("#war").display)
            self.assertFalse(app.query_one("#peace").display)
            self.assertFalse(app.query_one("#act-kill").display)     # only a story fight waits
            await pilot.click("#act-drug")
            await pilot.pause()
            self.assertIsInstance(app.screen, MenuScreen)
            hp = app.game.player.hp
            app._tick()                      # a fight waits while a menu is open
            self.assertEqual(app.game.player.hp, hp)
            await pilot.click(button(app.screen, "肉包子 ×3"))
            await pilot.pause()
            self.assertEqual(app.game.player.inventory["baozi"], 2)

    async def test_jing_comes_back_while_the_learning_menu_is_open(self):
        app = self.app(room="wuguan", skills={"basic_sword": 1}, money=100)
        async with app.run_test(size=SIZE) as pilot:
            coach = next(m for m in app.game.mobs_here() if m.npc.id == "coach")
            app.push_screen(MenuScreen(lambda: menus.learn_menu(app.game, coach.iid)))
            await pilot.pause()
            app.screen.action_run("learn basic_sword 10")
            await pilot.pause()
            p = app.game.player
            low = p.jing
            body = str(app.screen.query_one("#menu-body").content)
            self.assertIn(f"精神 [b]{low}/{p.max_jing}[/b]", body)
            button_before = app.screen.query_one("#opt-close")
            app._tick()
            await pilot.pause()
            self.assertGreater(p.jing, low)
            body = str(app.screen.query_one("#menu-body").content)
            self.assertIn(f"精神 [b]{p.jing}/{p.max_jing}[/b]", body)
            self.assertIs(app.screen.query_one("#opt-close"), button_before)   # not rebuilt

    async def test_learning_updates_the_menu_in_place(self):
        app = self.app(room="wuguan", money=100)
        async with app.run_test(size=SIZE) as pilot:
            coach = next(m for m in app.game.mobs_here() if m.npc.id == "coach")
            app.push_screen(MenuScreen(lambda: menus.learn_menu(app.game, coach.iid)))
            await pilot.pause()
            app.screen.action_run("learn basic_sword 1")      # first reply adds the reply box
            await pilot.pause()
            body = app.screen.query_one("#menu-body")
            app.screen.action_run("learn basic_sword 1")
            await pilot.pause()
            self.assertIs(app.screen.query_one("#menu-body"), body)
            self.assertRegex(str(body.content), rf"基本剑法\s+{app.game.player.skills['basic_sword']} / 25")

    async def test_a_tick_keeps_where_the_reply_box_was_scrolled(self):
        app = self.app(room="jg_hall", flags=["ch3_audience"])
        async with app.run_test(size=SIZE) as pilot:
            peiheng = next(m for m in app.game.mobs_here() if m.npc.id == "peiheng")
            app.push_screen(MenuScreen(lambda: menus.ask_menu(app.game, peiheng.iid)))
            await pilot.pause()
            app.screen.action_run("ask peiheng 夜枭堂")          # a reply longer than the box
            box = lambda: next(iter(app.screen.query("#menu-feedback-box")), None)
            self.assertTrue(await until(pilot, lambda: box() and box().scroll_y > 0))   # newest line in view
            box().scroll_home(animate=False)
            self.assertTrue(await until(pilot, lambda: box().scroll_y == 0))
            for _ in range(3):
                app._tick()
                await pilot.pause()
            self.assertEqual(box().scroll_y, 0)                # the player can read the start

    async def test_travel_by_clicking_a_place(self):
        app = self.app(room="wuguan", visited=["inn", "street_w", "wuguan"])
        async with app.run_test(size=SIZE) as pilot:
            await pilot.click("#act-travel")
            await pilot.pause()
            self.assertIsInstance(app.screen, MenuScreen)
            pos = find_link(app, "screen.leave('goto inn')")
            self.assertIsNotNone(pos)
            self.assertIsNone(find_link(app, "screen.leave('goto wuguan')"))   # already here
            await pilot.click(offset=pos)
            await pilot.pause()
            self.assertNotIsInstance(app.screen, MenuScreen)
            self.assertEqual(app.game.player.room, "inn")

    async def test_pressing_the_mouse_while_a_menu_is_rebuilt(self):
        app = self.app(skills={"basic_sword": 10, "yunxiu_sword": 10}, sect="yunxiu")
        async with app.run_test(size=SIZE) as pilot:
            app.action_skill("yunxiu_sword")
            await pilot.pause()
            body = app.screen.query_one("#menu-body")
            x, y = body.region.x + 2, body.region.y + 1
            for i in range(10):                                # the buttons change: a rebuild each time
                app.screen.action_run("enable sword yunxiu_sword" if i % 2 == 0 else "enable sword none")
                await asyncio.sleep(0)
                for event in (events.MouseDown, events.MouseUp):
                    app.post_message(event(None, x, y, 0, 0, 1, False, False, False, screen_x=x, screen_y=y))
                await pilot.pause()
            self.assertIsNone(app.return_code)
            self.assertIsInstance(app.screen, MenuScreen)

    async def test_using_the_last_potion_closes_its_menu(self):
        app = self.app(room="wild_road", inventory={"jinchuang": 1}, hp=40)
        async with app.run_test(size=SIZE) as pilot:
            app.action_cmd("go west")                 # wolves attack: in combat
            await pilot.pause()
            self.assertTrue(app.game.fighting)
            await pilot.click(offset=find_link(app, "app.item('jinchuang')"))
            await pilot.pause()
            await pilot.click(button(app.screen, "服用"))
            self.assertTrue(await until(pilot, lambda: not isinstance(app.screen, MenuScreen)))
            self.assertNotIn("jinchuang", app.game.player.inventory)
            self.assertEqual(app.game.player.hp, 110)

    async def test_autosave_after_each_command(self):
        app = self.app()
        async with app.run_test(size=SIZE):
            app.action_cmd("go east")
            self.assertEqual(load_player(self.save).room, "street_w")
            app.action_cmd("go north")
            self.assertEqual(load_player(self.save).room, "wuguan")

    async def test_autosave_every_few_ticks(self):
        app = self.app(hp=20)
        async with app.run_test(size=SIZE):
            for _ in range(AUTOSAVE_TICKS - 1):
                app._tick()
            self.assertEqual(load_player(self.save).hp, 20)     # not yet
            app._tick()
            self.assertEqual(load_player(self.save).hp, app.game.player.hp)
            self.assertGreater(app.game.player.hp, 20)

    async def test_unique_item_menus_offer_no_drop_or_sale(self):
        app = self.app(room="smithy", inventory={"token": 1, "wolf_pelt": 1})
        async with app.run_test(size=SIZE) as pilot:
            app.action_item("token")
            await pilot.pause()
            self.assertNotIn("丢掉", [str(b.label) for b in app.screen.query(Button)])
            await pilot.press("escape")
            app.action_npc("smith#1")
            await pilot.pause()
            await pilot.click(button(app.screen, "买卖…"))
            await pilot.pause()
            body = str(app.screen.query_one("#menu-body").content)
            self.assertIn("狼皮", body)
            self.assertNotIn("云岫令", body)

    async def test_story_shows_in_the_quest_tab_and_room(self):
        app = self.app(room="bandit_camp", sect="yunxiu")
        async with app.run_test(size=SIZE) as pilot:
            quests = str(app.query_one("#quests").content)
            self.assertIn("【云岫旧事】", quests)
            self.assertIn("→师父收下令牌时神色有些异样", quests)
            room = str(app.query_one("#room").content)
            self.assertIn("聚义厅后堂", room)
            await pilot.click(offset=find_link(app, "app.cmd('go south')"))   # locked: says why
            await pilot.pause()
            self.assertEqual(app.game.player.room, "bandit_camp")

    async def test_skill_menu_lists_grade_and_stages(self):
        app = self.app(skills={"wuxin_sword": 25}, sect="yunxiu")
        async with app.run_test(size=SIZE) as pilot:
            app.action_skill("wuxin_sword")
            await pilot.pause()
            body = str(app.screen.query_one("#menu-body").content)
            self.assertIn("二流", body)
            self.assertIn("20 级「云无心」（已领悟）", body)
            self.assertIn("40 级「岫藏锋」", body)
            self.assertIn("出岫无痕", body)
            self.assertIn("命中时 35% 几率令对手「破绽」+1 层", body)
            self.assertIn("施展后令自身「灵动」+2 层", body)
            self.assertIn("「破绽」每层所受伤害 +5%", body)

    async def test_skills_tab_keeps_the_basics_apart_and_can_hide_what_is_not_enabled(self):
        app = self.app(skills={"basic_sword": 30, "yunxiu_sword": 20, "wuxin_sword": 25, "basic_dodge": 10},
                       enabled={"sword": "wuxin_sword"}, sect="yunxiu")
        async with app.run_test(size=SIZE) as pilot:
            app.query_one("#tabs").active = "tab-skills"
            await pilot.pause()
            view = app.query_one("#skills")
            text = str(view.content)
            basics, arts = text.split("[b]武学[/b]")
            self.assertIn("基本剑法[/] 30 级   [dim]0/230[/]", basics)        # progress, in a column
            self.assertIn("基本轻功[/] 10 级   [dim]0/30[/]", basics)
            self.assertIn("基本轻功", basics)
            self.assertNotIn("云岫剑法", basics)
            self.assertLess(arts.index("无心出岫剑"), arts.index("云岫剑法"))   # what is in use first
            await pilot.click(offset=find_link(app, "app.toggle_skills()"))
            await pilot.pause()
            text = str(view.content)
            self.assertIn("无心出岫剑", text)
            self.assertNotIn("云岫剑法", text)
            self.assertIn("基本轻功", text)                                  # the basics always show
            self.assertIn("另有 1 门未激发，已隐藏", text)
            self.assertIn("显示全部武学", text)
            app.action_cmd("enable sword yunxiu_sword")                      # stays hidden-mode on redraw
            await pilot.pause()
            text = str(view.content)
            self.assertIn("云岫剑法", text)
            self.assertNotIn("无心出岫剑", text)

    async def test_status_panel_shows_states_on_both_sides(self):
        app = self.app(room="pine_valley")
        async with app.run_test(size=SIZE) as pilot:
            g = app.game
            m = next(m for m in g.mobs_here() if m.npc.id == "leopard")
            g.fighting = [m.iid]
            g.player.effects["bleed"] = [2, 3]
            m.effects["flaw"] = [1, 3]
            app.refresh_all()
            await pilot.pause()
            text = str(app.query_one("StatusPanel").content)
            self.assertIn("膂力 [b]17[/b]  根骨 [b]17[/b]  身法 [b]17[/b]  悟性 [b]17[/b]", text)
            self.assertIn("状态 [red]流血×2[/]", text)
            self.assertIn("花斑豹\n气血", text)
            self.assertTrue(text.endswith("状态 [red]破绽×1[/]"))

    async def test_quit_saves(self):
        app = self.app()
        async with app.run_test(size=SIZE) as pilot:
            app.action_cmd("go east")
            await pilot.press("ctrl+q")
        self.assertIn('"room": "street_w"', self.save.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
