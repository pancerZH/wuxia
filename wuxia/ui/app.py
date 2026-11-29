"""The Textual app: clicks and typed text both become engine commands."""

from __future__ import annotations

import random
from pathlib import Path

from textual import on
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import ModalScreen
from textual.widgets import Button, Footer, Input, TabbedContent, TabPane

from ..engine import Game, Msg, World, new_player
from ..engine.combat import usable_performs
from ..engine.save import load_player, save_player, slot_path
from . import menus
from .screens import ConfirmScreen, CreateScreen, MenuScreen
from .widgets import ActionBar, InventoryView, LogView, QuestView, RoomView, SkillsView, StatusPanel


AUTOSAVE_TICKS = 10      # also save every 10 ticks, for what changes without commands


class WuxiaApp(App):
    CSS_PATH = "app.tcss"
    BINDINGS = [
        Binding("ctrl+s", "cmd('save')", "存档"),
        Binding("f1", "cmd('help')", "帮助"),
        Binding("ctrl+q", "quit", "存档并退出", priority=True),
    ]

    def __init__(self, world: World, save_path: Path, new: bool = False,
                 tick: float | None = 1.0, rng: random.Random | None = None):
        super().__init__()
        self.world, self.save_path, self.new = world, save_path, new
        self.tick_interval, self.rng = tick, rng or random.Random()
        self.game: Game | None = None
        self.title = world.name
        self._ticks_since_save = 0
        self._save_failed = False

    def compose(self) -> ComposeResult:
        with Horizontal(id="main"):
            with Vertical(id="left"):
                with VerticalScroll(id="room-box"):
                    yield RoomView(id="room")
                yield LogView(id="log")
            with Vertical(id="right"):
                yield StatusPanel(id="status")
                with TabbedContent(id="tabs"):
                    with TabPane("背包", id="tab-inv"):
                        with VerticalScroll():
                            yield InventoryView(id="inv")
                    with TabPane("武功", id="tab-skills"):
                        with VerticalScroll():
                            yield SkillsView(id="skills")
                    with TabPane("记事", id="tab-quests"):
                        with VerticalScroll():
                            yield QuestView(id="quests")
        yield ActionBar(id="actions")
        yield Input(placeholder="输入命令，如：北、看 人物、学 武功 10（输入「帮助」查看全部）",
                    id="cmd", select_on_focus=False)
        yield Footer()

    def on_mount(self) -> None:
        self.query_one("#log").border_title = "消息"
        if not self.new and self.save_path.exists():
            self.start_game(load_player(self.save_path), [Msg("欢迎回来！进度会自动保存。", "gain")])
        else:
            self.push_screen(CreateScreen(self.world.name, self.rng), self._created)
        if self.tick_interval:
            self.set_interval(self.tick_interval, self._tick)

    def _created(self, result: tuple[str, dict[str, int]] | None) -> None:
        name, attrs = result
        paragraphs = self.world.intro.strip().split("\n\n")
        intro = [Msg("".join(line.strip() for line in para.splitlines())) for para in paragraphs]
        self.start_game(new_player(self.world, name, attrs), intro + [Msg("进度会自动保存。", "dim")])

    def start_game(self, player, greeting: list[Msg]) -> None:
        self.game = Game(self.world, player, self.rng, self.save_path)
        self.autosave()
        self.query_one(LogView).add(greeting)
        self.refresh_all()
        self.query_one("#cmd", Input).focus()

    # ---------- running commands ----------

    def run_command(self, line: str, echo: bool = False) -> list[Msg]:
        if self.game is None:
            return []
        msgs = self.game.do(line)
        self.autosave()
        self.query_one(LogView).add(([Msg(f"› {line}", "dim")] if echo else []) + msgs)
        self.refresh_all()
        return msgs

    def _tick(self) -> None:
        menu_open = isinstance(self.screen, ModalScreen)
        if self.game is None or (menu_open and self.game.fighting):
            return   # a fight waits while the player picks from a menu
        msgs = self.game.tick()
        self._ticks_since_save += 1
        if self._ticks_since_save >= AUTOSAVE_TICKS:
            self.autosave()
        self.query_one(LogView).add(msgs)
        self.refresh_all()
        if isinstance(self.screen, MenuScreen):
            self.screen.refresh_body(msgs)   # e.g. 精神 coming back or auto-training progress

    def autosave(self) -> None:
        """Save the player after every command, every few ticks, on quit and after a crash."""
        if self.game is None:
            return
        self._ticks_since_save = 0
        try:
            save_player(self.game.player, self.save_path)
        except OSError as e:
            if not self._save_failed and self.is_running:
                self.notify(f"自动保存失败：{e}", severity="error", timeout=10)
            self._save_failed = True
        else:
            self._save_failed = False

    def refresh_all(self) -> None:
        g = self.game
        if g is None:
            return
        self.query_one(RoomView).show(g)
        self.query_one(StatusPanel).show(g)
        self.query_one(InventoryView).show(g)
        self.query_one(SkillsView).show(g)
        self.query_one(QuestView).show(g)
        self.query_one(ActionBar).show(g)

    @on(Input.Submitted, "#cmd")
    def typed(self, event: Input.Submitted) -> None:
        line = event.value.strip()
        event.input.value = ""
        if line:
            self.run_command(line, echo=True)

    @on(Button.Pressed, "#actions Button")
    def shortcut(self, event: Button.Pressed) -> None:
        g = self.game
        if g is None:
            return
        action = event.button.id.removeprefix("act-")
        if action == "perform":
            choices = usable_performs(g)
            if len(choices) == 1:
                self.run_command(f"perform {choices[0].id}")
            else:
                self.push_screen(MenuScreen(lambda: menus.perform_menu(g)))
        elif action == "drug":
            self.push_screen(MenuScreen(lambda: menus.drug_menu(g)))
        elif action == "travel":
            self.push_screen(MenuScreen(lambda: menus.travel_menu(g)))
        elif action == "save":
            self.push_screen(MenuScreen(lambda: menus.save_menu(g)))
        else:
            self.run_command(action)
        self.query_one("#cmd", Input).focus()

    # ---------- actions used by clickable text ----------

    def action_cmd(self, line: str) -> None:
        self.run_command(line)

    def action_delete_slot(self, slot: int) -> None:
        def done(yes: bool | None) -> None:
            if yes:
                slot_path(self.save_path, slot).unlink(missing_ok=True)
                self.notify(f"已删除存档位 {slot}。")

        self.push_screen(ConfirmScreen(f"删除存档位 {slot}？此操作无法撤销。", "删除"), done)

    def action_npc(self, iid: str) -> None:
        self.push_screen(MenuScreen(lambda: menus.npc_menu(self.game, iid)))

    def action_ground(self, item_id: str) -> None:
        self.push_screen(MenuScreen(lambda: menus.ground_menu(self.game, item_id)))

    def action_prop(self, prop_id: str) -> None:
        self.push_screen(MenuScreen(lambda: menus.prop_menu(self.game, prop_id)))

    def action_item(self, item_id: str) -> None:
        self.push_screen(MenuScreen(lambda: menus.item_menu(self.game, item_id)))

    def action_skill(self, skill_id: str) -> None:
        self.push_screen(MenuScreen(lambda: menus.skill_menu(self.game, skill_id)))

    def action_toggle_skills(self) -> None:
        view = self.query_one(SkillsView)
        view.only_enabled = not view.only_enabled
        if self.game:
            view.show(self.game)

    async def action_quit(self) -> None:
        self.autosave()
        self.exit()
