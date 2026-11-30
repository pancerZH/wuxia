"""Main-screen widgets. Each one redraws itself from the game state."""

from __future__ import annotations

from rich.cells import cell_len
from rich.text import Text
from textual.app import ComposeResult
from textual.containers import Horizontal, VerticalScroll
from textual.markup import escape
from textual.widgets import Button, Static

from ..engine import Game, Msg
from ..engine.game import quest_log
from ..engine.model import ATTRS, DIRECTIONS
from ..engine.skills import attr, need_for, training_speed, training_status
from .menus import grade_label, link, type_summary

STYLES = {"info": "", "room": "bold", "say": "cyan", "combat": "", "gain": "bold yellow",
          "warn": "red", "dim": "dim"}
LOG_LIMIT = 400
PROGRESS_GAP = 3       # 武功 tab: spaces between the longest name-and-level and the progress column


def bar(value: int, maximum: int, color: str, width: int = 12) -> str:
    filled = round(width * max(0, value) / maximum) if maximum > 0 else 0
    return f"[{color}]{'█' * filled}[/][dim]{'░' * (width - filled)}[/] {max(0, value)}/{maximum}"


def exit_link(g: Game, d: str, dest: str) -> str:
    text = link(f"app.cmd('go {d}')", f"{DIRECTIONS[d]}·{g.world.rooms[dest].name}")
    return text if g.open(d) else f"[dim]{text}[/]"     # locked: clicking tells why


def room_markup(g: Game) -> str:
    r, w = g.room, g.world
    exits = "  ".join(exit_link(g, d, dest) for d, dest in g.exits().items())
    lines = [escape(r.desc), "", f"[b]出口[/b]  {exits or '无'}"]
    if (people := g.mobs_here()):
        names = []
        for m in people:
            name = link(f"app.npc('{m.iid}')", m.name)
            names.append(f"[red]{name}[/]" if m.iid in g.fighting else
                         f"[$warning]{name}[/]" if m.npc.aggressive else name)
        lines.append("[b]人物[/b]  " + "  ".join(names))
    if (props := g.props_here()):
        lines.append("[b]景物[/b]  " + "  ".join(link(f"app.prop('{pr.id}')", pr.name) for pr in props))
    if (things := g.ground_here()):
        lines.append("[b]地上[/b]  " + "  ".join(
            link(f"app.ground('{i}')", w.items[i].name + (f"×{n}" if n > 1 else ""))
            for i, n in things.items()))
    return "\n".join(lines)


class RoomView(Static):
    def show(self, g: Game) -> None:
        self.border_title = f"{g.room.name} · {g.room.area}" if g.room.area else g.room.name
        self.update(room_markup(g))


class LogView(VerticalScroll):
    def on_mount(self) -> None:
        self.anchor()

    def add(self, msgs: list[Msg]) -> None:
        if not msgs:
            return
        at_bottom = self._anchored or self.scroll_y >= self.max_scroll_y - 1
        self.mount(*(Static(Text(m.text, style=STYLES.get(m.kind, "")), classes="msg") for m in msgs))
        extra = len(self.children) - LOG_LIMIT
        if extra > 0:
            for child in list(self.children)[:extra]:
                child.remove()
        if at_bottom:
            self.anchor()
            self.call_after_refresh(self.scroll_end, animate=False)


def effects_line(g: Game, a) -> str | None:
    """States on someone, buffs in green and harmful ones in red, e.g. 流血×2 灵动×1."""
    w = g.world
    parts = [f"[{'green' if w.effects[e].buff else 'red'}]{escape(w.effects[e].name)}×{n}[/]"
             for e, (n, _) in a.effects.items()]
    return "状态 " + " ".join(parts) if parts else None


class StatusPanel(Static):
    def show(self, g: Game) -> None:
        p, w = g.player, g.world
        self.border_title = p.name
        sect = w.sects.get(p.sect, "无门无派")
        master = f" · 师父 {escape(w.npcs[p.master].name)}" if p.master else ""
        weapon = w.items[p.weapon].name if p.weapon else "空手"
        armor = w.items[p.armor].name if p.armor else "无"
        lines = [
            f"[b]{escape(sect)}[/b]{master}",
            "气血 " + bar(p.hp, p.max_hp, "red"),
            "内力 " + bar(p.neili, p.max_neili, "dodgerblue"),
            "精神 " + bar(p.jing, p.max_jing, "green"),
            "  ".join(f"{label} [b]{attr(w, p, a)}[/b]" for a, label in ATTRS.items()),
            f"经验 [b]{p.exp}[/b]  潜能 [b]{p.pot}[/b]  银两 [b]{p.money}[/b]",
            "  ".join(f"{escape(label)} [b]{p.vars.get(k, 0)}[/b]" for k, label in w.vars.items()) if w.vars else None,
            f"兵器 {escape(weapon)}  护具 {escape(armor)}",
        ]
        if p.meditating and not g.training:
            lines.append("[dodgerblue]正在打坐运功……[/]")
        if (train := training_status(g)):
            speed = training_speed(g)
            tag = f" [dim]时间加速 {speed}倍速[/]" if speed else ""
            lines.append(f"[green]{escape(train)}[/]{tag}")
        lines.append(effects_line(g, p))
        for iid in g.fighting:
            m = g.mobs[iid]
            lines += ["", f"[b red]对手[/] {escape(m.name)}", "气血 " + bar(m.hp, m.max_hp, "red"), effects_line(g, m)]
        self.update("\n".join(x for x in lines if x is not None))


class InventoryView(Static):
    def show(self, g: Game) -> None:
        p, w = g.player, g.world
        if not p.inventory:
            self.update("[dim]身上空空如也。[/]")
            return
        lines = []
        for iid, n in p.inventory.items():
            it = w.items[iid]
            mark = " [green]（已装备）[/]" if iid in (p.weapon, p.armor) else ""
            count = f" ×{n}" if n > 1 else ""
            lines.append(link(f"app.item('{iid}')", it.name + count) + mark)
        self.update("\n".join(lines))


class SkillsView(Static):
    """基本功夫 apart from the other arts, which can be cut down to those enabled."""

    only_enabled = False

    def show(self, g: Game) -> None:
        p, w = g.player, g.world
        lines = [f"[dim]有效等级：{type_summary(g)}[/]", ""]
        if not p.skills:
            lines.append("[dim]还什么武功都不会。四处走走，找人请教些基本功夫吧。[/]")
            self.update("\n".join(lines))
            return

        def head(sid: str) -> str:            # name, grade and level, as plain text
            s = w.skills[sid]
            return s.name + ("" if s.basic else " " + w.grades[s.grade].name) + f" {p.skills[sid]} 级"

        def progress(sid: str) -> str:
            return f"{p.points.get(sid, 0)}/{need_for(w, w.skills[sid], p.skills[sid])}"

        def section(title: str, sids: list[str]) -> list[str]:
            """One line per art; the progress, and what it is enabled on, line up in columns."""
            column = max((cell_len(head(sid)) for sid in sids), default=0) + PROGRESS_GAP
            width = max((len(progress(sid)) for sid in sids), default=0)
            out = ["", f"[b]{title}[/b]"]
            for sid in sids:
                s, lv = w.skills[sid], p.skills[sid]
                used = [w.skill_types[t] for t, x in p.enabled.items() if x == sid]
                mark = f"{' ' * (width - len(progress(sid)))}  [green]→{'、'.join(used)}[/]" if used else ""
                grade = "" if s.basic else " " + grade_label(w, s.grade)
                pad = " " * (column - cell_len(head(sid)))
                out.append(link(f"app.skill('{sid}')", s.name) + f"{grade} {lv} 级{pad}[dim]{progress(sid)}[/]{mark}")
            return out

        basics = [sid for sid in p.skills if w.skills[sid].basic]
        enabled = set(p.enabled.values())
        arts = sorted((sid for sid in p.skills if not w.skills[sid].basic), key=lambda sid: sid not in enabled)
        hidden = [sid for sid in arts if sid not in enabled] if self.only_enabled else []
        toggle = "显示全部武学" if self.only_enabled else "隐藏未激发的武学"
        lines.append(f"[@click=app.toggle_skills()][reverse] {toggle} [/][/]")
        if basics:
            lines += section("基本功夫", basics)
        shown = [sid for sid in arts if sid not in hidden]
        if arts:
            lines += section("武学", shown)
            if not shown:
                lines.append("[dim]还没有激发任何武学。[/]")
            if hidden:
                lines.append(f"[dim]另有 {len(hidden)} 门未激发，已隐藏。[/]")
        self.update("\n".join(lines))


class QuestView(Static):
    STYLES = {"【": "bold", "✓": "dim", "→": "bold yellow"}

    def show(self, g: Game) -> None:
        lines = quest_log(g)
        if not lines:
            self.update("[dim]暂时没有什么要紧的事。[/]")
            return
        self.update(Text("\n").join(Text(line, style=self.STYLES.get(line[0], "")) for line in lines))


class ActionBar(Horizontal):
    """Shortcut buttons; the combat set replaces the normal set during a fight."""

    def compose(self) -> ComposeResult:
        with Horizontal(id="peace"):
            yield Button("观察", id="act-look", compact=True)
            yield Button("打坐", id="act-meditate", compact=True)
            yield Button("停止挂机", id="act-stop", compact=True, variant="warning")
            yield Button("去往", id="act-travel", compact=True)
            yield Button("存/读档", id="act-save", compact=True)
            yield Button("帮助", id="act-help", compact=True)
        with Horizontal(id="war"):
            yield Button("动手", id="act-kill", compact=True, variant="primary")
            yield Button("绝招", id="act-perform", compact=True, variant="warning")
            yield Button("服药", id="act-drug", compact=True, variant="success")
            yield Button("逃跑", id="act-flee", compact=True, variant="error")

    def show(self, g: Game) -> None:
        fighting = bool(g.fighting)
        self.query_one("#peace").display = not fighting
        self.query_one("#war").display = fighting
        self.query_one("#act-stop").display = bool(g.training)
        self.query_one("#act-kill").display = g.held      # a story fight waits for the first blow
