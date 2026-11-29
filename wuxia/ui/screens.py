"""Pop-up menus and character creation."""

from __future__ import annotations

import random
from typing import Callable

from rich.text import Text
from textual import on
from textual.app import ComposeResult
from textual.containers import Grid, Horizontal, Vertical, VerticalScroll
from textual.markup import escape
from textual.screen import ModalScreen, Screen
from textual.widgets import Button, Input, Static

from ..engine import Msg, roll_attrs
from ..engine.model import ATTRS
from .menus import Menu
from .widgets import STYLES

FEEDBACK_LINES = 6
MENU_HEIGHT = 0.9          # share of the screen a menu may use; keep in step with app.tcss
ATTR_HINTS = {"str": "伤害", "con": "气血", "dex": "闪避", "int": "学武"}


class MenuScreen(ModalScreen):
    """A menu rebuilt from the game state each time it is drawn."""

    BINDINGS = [("escape", "close", "关闭")]
    # No text selection in menus: a mouse press that lands on a widget a redraw has just
    # removed made Textual's selection code crash (the widget has no parent any more).
    ALLOW_SELECT = False

    def __init__(self, build: Callable[[], Menu | None]):
        super().__init__()
        self.build = build
        self.menu: Menu | None = None
        self.feedback: list[Msg] = []
        self.restore_y: float | None = None
        self.suspended = False      # a submenu is open on top of this one

    def compose(self) -> ComposeResult:
        self.menu = self.build()
        if self.menu is None:          # e.g. the last potion was just used up
            self.call_later(self.action_close)
            return
        # Only the body scrolls, so in a short window the replies and the buttons
        # (关闭 included) always stay on screen.
        with Vertical(id="menu"):
            yield Static(f"[b]{escape(self.menu.title)}[/b]", id="menu-title")
            if self.menu.body:
                with VerticalScroll(id="menu-scroll"):
                    yield Static(self.menu.body, id="menu-body")
            if self.feedback:
                with VerticalScroll(id="menu-feedback-box"):
                    yield Static(self._feedback_text(), id="menu-feedback")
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

    def action_leave(self, command: str) -> None:
        """Close the menu, then run the command (e.g. walking off somewhere)."""
        self.dismiss()
        self.app.run_command(command)

    def action_run(self, command: str) -> None:
        # Keep the last few lines, so pressing the same button again still visibly adds a reply.
        self.feedback = (self.feedback + self.app.run_command(command))[-FEEDBACK_LINES:]
        # Redraw later: awaiting recompose here would deadlock when a link inside this
        # screen triggered the action, since recompose waits to remove that very widget.
        self.call_later(self._redraw)

    def _feedback_text(self) -> Text:
        return Text("\n").join(Text(m.text, style=STYLES.get(m.kind, "")) for m in self.feedback)

    def _update(self, menu: Menu | None) -> bool:
        """Change texts and button labels in place if the widget structure stays the same, so
        no widget is removed under the mouse; False means the menu has to be rebuilt."""
        old = self.menu

        def shape(m: Menu):
            return m.title, bool(m.body), len(m.options)

        if menu is None or old is None or shape(menu) != shape(old) \
                or bool(self.feedback) != bool(self.query("#menu-feedback")):
            return False
        self.menu = menu
        for body in self.query("#menu-body"):
            body.update(menu.body)
        for i, opt in enumerate(menu.options):
            for btn in self.query(f"#opt-{i}"):
                btn.label = opt.label
                btn.variant = opt.variant
        for fb in self.query("#menu-feedback"):
            fb.update(self._feedback_text())
        self.call_after_refresh(self._fit)
        return True

    async def _redraw(self) -> None:
        if not self._update(self.build()):
            # Stay where the player had scrolled the body to. Quick repeated clicks redraw again
            # before the restore has happened, so keep the pending value until it is applied.
            if self.restore_y is None:
                self.restore_y = next((m.scroll_y for m in self.query("#menu-scroll")), 0)
            await self.recompose()
            self.call_after_refresh(self._fit)
        # Only after a new reply: a tick must not pull back a player reading an older line.
        for box in self.query("#menu-feedback-box"):
            box.call_after_refresh(box.scroll_end, animate=False)

    def refresh_body(self, msgs: list[Msg] = ()) -> None:
        """Show changed numbers (e.g. 精神 coming back, auto-training progress); a change of
        buttons waits for the player's next action, so a tick never rebuilds under the mouse."""
        if msgs:
            self.feedback = (self.feedback + list(msgs))[-FEEDBACK_LINES:]
        if self._update(self.build()) and msgs:
            for box in self.query("#menu-feedback-box"):
                box.call_after_refresh(box.scroll_end, animate=False)

    def on_mount(self) -> None:
        self.call_after_refresh(self._fit)

    def on_screen_suspend(self) -> None:
        self.suspended = True

    def on_screen_resume(self) -> None:
        """Back from a submenu: what was done there may have changed this menu, or ended it
        (the person it is about may have left)."""
        if self.suspended:
            self.suspended = False
            self.call_later(self._redraw)

    def on_resize(self) -> None:
        self.call_after_refresh(self._fit)

    def _fit(self) -> None:
        """Let the body take what is left of the menu's maximum height, then scroll.

        CSS cannot say "shrink to the content, but give way to the buttons", so the
        body's max-height is set from the measured heights of everything else.
        """
        menus, bodies = self.query("#menu"), self.query("#menu-scroll")
        if not menus or not bodies:
            return
        menu, body = menus.first(), bodies.first()
        frame = menu.region.height - menu.content_region.height
        others = sum(w.region.height + w.styles.margin.top + w.styles.margin.bottom
                     for w in menu.children if w is not body)
        room = int(self.size.height * MENU_HEIGHT) - frame - others - body.styles.margin.top
        body.styles.max_height = max(3, room)
        body.call_after_refresh(self._restore_scroll, body)   # once the body can scroll again

    def _restore_scroll(self, body: VerticalScroll, tries: int = 10) -> None:
        if not body.is_attached or self.restore_y is None:
            return
        if body.max_scroll_y < self.restore_y and tries > 0:
            # The new max-height may not be laid out yet; scrolling now would clamp to the top.
            body.call_after_refresh(self._restore_scroll, body, tries - 1)
            return
        body.scroll_to(y=self.restore_y, animate=False, immediate=True)
        self.restore_y = None

    def action_close(self) -> None:
        # Not `return self.dismiss()`: call_later awaits what its callback returns, and
        # awaiting dismiss from this screen's own message loop raises ScreenError.
        self.dismiss()


class ConfirmScreen(ModalScreen[bool]):
    """Ask before something that cannot be undone; dismisses with True to go ahead."""

    BINDINGS = [("escape", "dismiss(False)", "取消")]
    AUTO_FOCUS = "#no"          # Enter alone must not delete anything

    def __init__(self, question: str, yes: str):
        super().__init__()
        self.question, self.yes = question, yes

    def compose(self) -> ComposeResult:
        with Vertical(id="confirm"):
            yield Static(self.question)
            with Horizontal(id="confirm-buttons"):
                yield Button(self.yes, id="yes", variant="error")
                yield Button("取消", id="no")

    @on(Button.Pressed)
    def pressed(self, event: Button.Pressed) -> None:
        event.stop()
        self.dismiss(event.button.id == "yes")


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
