"""Click menus built from game state. Every choice ends up as an ordinary command string."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

from rich.cells import cell_len
from textual.markup import escape

from ..engine import Game
from ..engine.combat import usable_performs
from ..engine.skills import eff, need_points


@dataclass
class Option:
    label: str
    command: str = ""
    submenu: Callable[[], "Menu | None"] | None = None
    stay: bool = False          # keep the menu open and redraw it after running
    variant: str = "default"


@dataclass
class Menu:
    title: str
    body: str = ""              # markup; may contain [@click=screen.run('...')] links
    options: list[Option] = field(default_factory=list)


def link(action: str, label: str) -> str:
    return f"[@click={action}]{escape(label)}[/]"


def run(command: str, label: str) -> str:
    """A link that runs a command and keeps the menu open."""
    return f"[@click=screen.run('{command}')][b] {escape(label)} [/b][/]"


def pad(text: str, width: int) -> str:
    return text + " " * max(0, width - cell_len(text))


def npc_menu(g: Game, iid: str) -> Menu | None:
    m = g.mobs.get(iid)
    if m is None or not m.alive or m.room != g.player.room:
        return None
    n = m.npc
    opts = []
    if n.talk:
        opts.append(Option("交谈", f"talk {iid}", stay=True))
    if n.ask:
        opts.append(Option("打听…", submenu=lambda: ask_menu(g, iid)))
    if n.sells:
        opts.append(Option("买卖…", submenu=lambda: shop_menu(g, iid)))
    if n.teaches:
        opts.append(Option("学艺…", submenu=lambda: learn_menu(g, iid)))
    if n.master and g.player.sect != n.sect:
        opts.append(Option("拜师", f"apprentice {iid}", variant="primary"))
    if n.can_fight:
        opts.append(Option("动手", f"kill {iid}", variant="error"))
    return Menu(m.name, escape(g.describe_mob(m)), opts)


def ask_menu(g: Game, iid: str) -> Menu | None:
    m = g.mobs.get(iid)
    if m is None or not m.alive:
        return None
    opts = [Option(f"问「{topic}」", f"ask {iid} {topic}", stay=True) for topic in m.npc.ask]
    if m.npc.teaches:
        opts.append(Option("学艺…", submenu=lambda: learn_menu(g, iid), variant="primary"))
    return Menu(f"向{m.name}打听", "想打听些什么？回答会显示在下面。", opts)


def shop_menu(g: Game, iid: str) -> Menu | None:
    m = g.mobs.get(iid)
    if m is None or not m.alive:
        return None
    w, p = g.world, g.player
    lines = [f"你身上有 [b]{p.money}[/b] 两银子。", "", "[b]买[/b]"]
    for item_id in m.npc.sells:
        it = w.items[item_id]
        lines.append(f"  {pad(escape(it.name), 10)}{it.value:>4} 两  "
                     f"{run(f'buy {item_id}', '买 1')} {run(f'buy {item_id} 5', '买 5')}")
    sellable = [(w.items[i], n) for i, n in p.inventory.items() if w.items[i].value and not w.items[i].unique]
    lines += ["", "[b]卖[/b]"] + (
        [f"  {pad(escape(it.name) + f' ×{n}', 12)}{max(1, it.value // 2):>4} 两  "
         f"{run(f'sell {it.id}', '卖 1')} {run(f'sell {it.id} {n}', '全卖')}"
         for it, n in sellable] or ["  （没有能卖的东西）"])
    return Menu(f"{m.name}的买卖", "\n".join(lines))


def learn_menu(g: Game, iid: str) -> Menu | None:
    m = g.mobs.get(iid)
    if m is None or not m.alive:
        return None
    w, p = g.world, g.player
    head = f"潜能 [b]{p.pot}[/b]　精神 [b]{p.jing}/{p.max_jing}[/b]　银两 [b]{p.money}[/b]"
    if m.npc.price:
        head += f"　学费每次 {m.npc.price} 两"
    lines = [head, ""]
    for sid in m.npc.teaches:
        s = w.skills[sid]
        mine, theirs = p.skills.get(sid, 0), m.skills.get(sid, 0)
        lines.append(f"{pad(escape(s.name), 10)} {mine:>3} / {theirs:<3} 级  "
                     f"{run(f'learn {sid} 1', '学 1 次')} {run(f'learn {sid} 10', '学 10 次')}")
    return Menu(f"向{m.name}学艺", "\n".join(lines))


def ground_menu(g: Game, item_id: str) -> Menu | None:
    if not g.ground_here().get(item_id):
        return None
    it = g.world.items[item_id]
    return Menu(it.name, escape(g.describe_item(it)), [Option("捡起来", f"get {item_id}", variant="primary")])


def item_menu(g: Game, item_id: str) -> Menu | None:
    p = g.player
    if not p.inventory.get(item_id):
        return None
    it = g.world.items[item_id]
    opts = []
    if it.kind in ("weapon", "armor"):
        worn = item_id in (p.weapon, p.armor)
        opts.append(Option("卸下" if worn else "装备", f"{'unwield' if worn else 'wield'} {item_id}", stay=True))
    if it.kind == "drug":
        opts.append(Option("服用", f"eat {item_id}", stay=True, variant="success"))
    if it.kind == "book":
        opts += [Option("研读 1 遍", f"read {item_id} 1", stay=True),
                 Option("研读 10 遍", f"read {item_id} 10", stay=True)]
    if not it.unique:
        opts.append(Option("丢掉", f"drop {item_id}", variant="error"))
    body = escape(g.describe_item(it)) + f"\n\n你有 {p.inventory[item_id]} 件。"
    return Menu(it.name, body, opts)


def skill_menu(g: Game, skill_id: str) -> Menu | None:
    w, p = g.world, g.player
    if skill_id not in p.skills:
        return None
    s = w.skills[skill_id]
    lv = p.skills[skill_id]
    lines = [f"{lv} 级　进度 {p.points.get(skill_id, 0)}/{need_points(lv)}　"
             f"类型：{'、'.join(w.skill_types[t] for t in s.types)}", escape(s.desc)]
    if s.moves:
        lines += ["", "招式：" + "、".join(f"「{escape(mv.name)}」" for mv in s.moves)]
    if s.perform:
        pf = s.perform
        lines.append(f"绝招：「{escape(pf.name)}」 内力 {pf.cost}，冷却 {pf.cooldown} 回合")
    opts = []
    if not s.basic:
        for t in s.types:
            if p.enabled.get(t) == skill_id:
                opts.append(Option(f"取消激发为{w.skill_types[t]}", f"enable {t} none", stay=True))
            else:
                opts.append(Option(f"激发为{w.skill_types[t]}", f"enable {t} {skill_id}", stay=True, variant="primary"))
        if skill_id in p.enabled.values():
            opts += [Option("练习 1 遍", f"practice {skill_id} 1", stay=True),
                     Option("练习 10 遍", f"practice {skill_id} 10", stay=True)]
        if s.perform and s.perform.heal and skill_id in p.enabled.values():
            opts.append(Option(f"施展「{s.perform.name}」", f"perform {skill_id}", stay=True, variant="success"))
    return Menu(s.name, "\n".join(lines), opts)


def perform_menu(g: Game) -> Menu:
    p = g.player
    opts = []
    for s in usable_performs(g):
        pf = s.perform
        cd = p.cooldowns.get(s.id)
        state = f"冷却 {cd} 回合" if cd else f"内力 {pf.cost}"
        opts.append(Option(f"{pf.name}（{state}）", f"perform {s.id}", variant="warning"))
    return Menu("施展绝招", "" if opts else "你现在没有可以施展的绝招。", opts)


def drug_menu(g: Game) -> Menu:
    w, p = g.world, g.player
    drugs = [(w.items[i], n) for i, n in p.inventory.items() if w.items[i].kind == "drug"]
    return Menu("服药", "" if drugs else "你身上没有药。",
                [Option(f"{it.name} ×{n}", f"eat {it.id}", variant="success") for it, n in drugs])


def type_summary(g: Game) -> str:
    w, p = g.world, g.player
    return "　".join(f"{label}{eff(w, p, t)}" for t, label in w.skill_types.items())
