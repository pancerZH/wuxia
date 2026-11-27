"""Pop-up menus and character creation."""

from __future__ import annotations

import random
from typing import Callable

from rich.text import Text
from textual import on
from textual.app import ComposeResult
from textual.containers import Grid, Horizontal, Vertical
from textual.markup import escape
from textual.screen import ModalScreen, Screen
from textual.widgets import Button, Input, Static

from ..engine import Msg, roll_attrs
from ..engine.model import ATTRS
from .menus import Menu
from .widgets import STYLES

FEEDBACK_LINES = 6
ATTR_HINTS = {"str": "伤害", "con": "气血", "dex": "闪避", "int": "学武"}


class MenuScreen(ModalScreen):
    """A menu rebuilt from the game state each time it is drawn."""

    BINDINGS = [("escape", "close", "关闭")]

    def __init__(self, build: Callable[[], Menu | None]):
        super().__init__()
        self.build = build
        self.menu: Menu | None = None
        self.feedback: list[Msg] = []

    def compose(self) -> ComposeResult:
        self.menu = self.build()
        if self.menu is None:
            self.call_later(self.dismiss)
            return
        with Vertical(id="menu"):
            yield Static(f"[b]{escape(self.menu.title)}[/b]", id="menu-title")
            if self.menu.body:
                yield Static(self.menu.body, id="menu-body")
            if self.feedback:
                yield Static(Text("\n").join(Text(m.text, style=STYLES.get(m.kind, "")) for m in self.feedback),
                             id="menu-feedback")
            with Grid(id="menu-options"):
                for i, opt in enumerate(self.menu.options):
                    yield Button(opt.label, id=f"opt-{i}", variant=opt.variant)
                yield Button("关闭", id="opt-close")

    @on(Button.Pressed)
    def pressed(self, event: Button.Pressed) -> None:
        event.stop()
        if event.button.id == "opt-close" or self.menu is None:
            self.dismiss()
            return
        opt = self.menu.options[int(event.button.id.removeprefix("opt-"))]
        if opt.submenu:
            self.app.push_screen(MenuScreen(opt.submenu))
        elif opt.stay:
            self.action_run(opt.command)
        else:
            self.dismiss()
            self.app.run_command(opt.command)

    def action_run(self, command: str) -> None:
        # Keep the last few lines, so pressing the same button again still visibly adds a reply.
        self.feedback = (self.feedback + self.app.run_command(command))[-FEEDBACK_LINES:]
        # Redraw later: awaiting recompose here would deadlock when a link inside this
        # screen triggered the action, since recompose waits to remove that very widget.
        self.call_later(self.recompose)

    def action_close(self) -> None:
        self.dismiss()


class CreateScreen(Screen):
    """Pick a name and roll the four attributes; dismisses with (name, attrs)."""

    def __init__(self, world_name: str, rng: random.Random):
        super().__init__()
        self.world_name, self.rng = world_name, rng
        self.attrs = roll_attrs(rng)

    def compose(self) -> ComposeResult:
        with Vertical(id="create"):
            yield Static(f"[b]{self.world_name}[/b]　·　创建角色", id="create-title")
            yield Input(placeholder="你的名字", id="name", max_length=8, select_on_focus=False)
            yield Static(id="attrs")
            with Horizontal(id="create-buttons"):
                yield Button("重掷天赋", id="reroll")
                yield Button("踏入江湖", id="start", variant="primary")

    def on_mount(self) -> None:
        self._show()
        self.query_one("#name", Input).focus()

    def _show(self) -> None:
        lines = [f"{label}（{ATTR_HINTS[a]}）  [b]{self.attrs[a]:>2}[/b]  {'■' * (self.attrs[a] - 10)}"
                 for a, label in ATTRS.items()]
        self.query_one("#attrs", Static).update("\n".join(lines))

    @on(Button.Pressed, "#reroll")
    def reroll(self) -> None:
        self.attrs = roll_attrs(self.rng)
        self._show()

    @on(Button.Pressed, "#start")
    @on(Input.Submitted, "#name")
    def start(self) -> None:
        name = self.query_one("#name", Input).value.strip() or "无名氏"
        self.dismiss((name, self.attrs))
