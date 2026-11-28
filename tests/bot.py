"""A scripted player that plays the main line with ordinary commands and ticks only."""

from __future__ import annotations

from collections import deque

from wuxia.engine import Game
from wuxia.engine.skills import exp_cap, neili_cap

BASICS = ["basic_sword", "basic_dodge", "basic_parry", "basic_force"]
SECT = ["yunxiu_sword", "guiyuan", "tuxue_step"]
SECRET = ["wuxin_sword", "zhihuan"]


class Bot:
    def __init__(self, game: Game, max_ticks: int = 20000):
        self.g, self.p = game, game.player
        self.ticks, self.max_ticks = 0, max_ticks
        self.texts: list[str] = []
        self.deaths = 0
        self.actions = 0
        self.brave = False       # fight a boss to the end instead of fleeing at low health
        self.weak_spots = True   # follow up the clues that weaken a boss
        self.mercy = False       # chapter 4: let 明净 go (the 夜枭 road in chapter 5) instead of 戒律院

    # ---------- basics ----------

    def do(self, line: str) -> list[str]:
        self.actions += 1
        if self.actions > self.max_ticks * 5:
            raise RuntimeError(f"stuck at {self.p.room}: exp {self.p.exp}, last command {line!r}")
        out = [m.text for m in self.g.do(line)]
        self.texts += out
        self._fight()
        return out

    def tick(self) -> None:
        if self.ticks >= self.max_ticks:
            raise RuntimeError(f"ran out of time at {self.p.room}: exp {self.p.exp}")
        self.ticks += 1
        exp_before = self.p.exp
        self.texts += [m.text for m in self.g.tick()]
        if self.p.exp < exp_before:          # experience is only ever lost by being knocked out
            self.deaths += 1

    def _fight(self) -> None:
        p, g = self.p, self.g
        while g.fighting:
            if g.held:                       # a story fight: strike first
                self.texts += [m.text for m in g.do(f"kill {g.fighting[0]}")]
            weakest = min(g.fighting, key=lambda i: g.mobs[i].max_hp)   # several at once: the small fry first
            if weakest != g.fighting[0]:
                self.texts += [m.text for m in g.do(f"kill {weakest}")]
            if p.hp < p.max_hp * 0.35:
                drug = next((i for i in ("zijin_dan", "jinchuang", "wild_fruit", "baozi") if i in p.inventory), None)
                if drug:
                    self.g.do(f"eat {drug}")
                elif p.hp < p.max_hp * 0.2 and not self.brave:
                    self.texts += [m.text for m in self.g.do("flee")]
            if p.neili >= 40:
                self.texts += [m.text for m in self.g.do("perform")]
            self.tick()

    def rest(self, hp: float = 0.95) -> None:
        p = self.p
        while p.hp < p.max_hp * hp or p.jing < p.max_jing * 0.95:
            self.tick()
            self._fight()

    def goto(self, dest: str) -> None:
        for _ in range(5):           # fleeing from a fight on the way leaves the bot off its path
            deaths = self.deaths
            for d in self.path(dest):
                before = self.p.room
                self.do(f"go {d}")
                if self.p.room != self.g.world.rooms[before].exits[d]:
                    break            # blocked, knocked out or fled
            if self.p.room == dest or self.deaths > deaths:
                return               # arrived, or knocked out: the caller decides what next
            self.rest(0.8)

    def path(self, dest: str) -> list[str]:
        rooms = self.g.world.rooms
        prev: dict[str, tuple[str, str] | None] = {self.p.room: None}
        queue = deque([self.p.room])
        while queue:
            r = queue.popleft()
            for d, nxt in rooms[r].exits.items():
                if nxt not in prev and self.g.open(d, r):
                    prev[nxt] = (r, d)
                    queue.append(nxt)
        steps = []
        while prev.get(dest):
            dest, d = prev[dest]
            steps.append(d)
        return steps[::-1]

    def learn(self, skill: str, times: int = 50) -> None:
        """Learn until the teacher, experience, potential or money says stop."""
        while True:
            out = self.do(f"learn {skill} {times}")
            if not any("精神不济" in t for t in out):
                return
            self.rest()

    def buy(self, room: str, item: str, n: int = 1) -> None:
        self.goto(room)
        self.do(f"buy {item} {n}")

    def hunt(self, room: str, npc: str) -> None:
        """Go to a room and fight one of its mobs (aggressive ones attack on arrival)."""
        self.goto(room)
        self.rest(0.8)
        target = next((m for m in self.g.mobs_here() if m.npc.id == npc), None)
        if target:
            self.do(f"kill {target.iid}")
        else:
            self.tick()      # wait for it to respawn
        self.do("get all")

    # ---------- the main line ----------

    def train_basics(self) -> None:
        self.goto("wuguan")
        for s in BASICS:
            self.learn(s)

    def stock_up(self) -> None:
        p = self.p
        if "wolf_pelt" in p.inventory:
            self.goto("smithy")
            self.do(f"sell wolf_pelt {p.inventory['wolf_pelt']}")
        if not p.weapon and p.money >= 30:
            self.buy("smithy", "iron_sword")
            self.do("wield iron_sword")
        if not p.armor and p.money >= 60:
            self.buy("smithy", "leather_armor")
            self.do("wear leather_armor")
        need = min(4 - p.inventory.get("jinchuang", 0), p.money // 12)
        if need > 0:
            self.buy("pharmacy", "jinchuang", need)

    def grind(self, level: int) -> None:
        """Fight and train until the basic skills reach `level`."""
        p = self.p
        stuck_at = -1    # exp at which training last made no progress (out of potential or money)
        while min(p.skills.get(s, 0) for s in BASICS) < level:
            if exp_cap(p.exp) > min(p.skills.get(s, 0) for s in BASICS) and p.exp != stuck_at:
                before = sum(p.skills.values())
                self.stock_up()
                self.train_basics()
                if sum(p.skills.values()) == before:
                    stuck_at = p.exp
            elif p.exp < 150:
                self.hunt("pine_forest", "wolf")
            else:
                self.hunt("rock_slope", "bandit")

    def get_token(self) -> None:
        p = self.p
        while "token" not in p.inventory:
            while p.money + 12 * p.inventory.get("jinchuang", 0) < 60:
                self.hunt("rock_slope", "bandit")      # earn silver for medicine
            self.stock_up()
            self.goto("inn")
            self.rest(1.0)
            self.goto("bandit_camp")
            self.do("get all")

    def join_sect(self) -> None:
        while not self.p.sect:           # knocked out on the way: rest and try again
            self.rest()
            self.goto("main_hall")
            self.do("apprentice master")
        self.do("wield qingfeng_sword")
        for s in SECT:
            self.learn(s)
        self.do("enable sword yunxiu_sword")
        self.do("enable parry yunxiu_sword")
        self.do("enable force guiyuan")
        self.do("enable dodge tuxue_step")

    def meditate(self) -> None:
        if self.p.neili >= self.p.max_neili >= neili_cap(self.g.world, self.p):
            return                     # at the cap there is nothing to gain
        self.do("meditate")
        while self.p.meditating:
            self.tick()

    def play(self) -> None:
        self.chapter1()

    def chapter1(self) -> None:
        self.goto("inn")
        self.do("ask old_escort 山贼")
        self.train_basics()
        self.grind(18)
        self.get_token()
        self.join_sect()
        self.meditate()
        self.hunt("rock_slope", "bandit")

    # ---------- chapter 2: 云岫旧事 ----------

    def has(self, flag: str) -> bool:
        return self.g.met(flag)

    def ready(self) -> None:
        """Medicine in the bag, full health and neili."""
        self.stock_up()
        self.goto("inn")
        self.rest(1.0)
        self.meditate()

    def train_sect(self) -> None:
        """Learn the basics from 林砚 and the sect arts from the master, as far as allowed."""
        self.goto("sword_yard")
        for s in BASICS:
            self.learn(s)
        self.goto("main_hall")
        for s in SECT:
            self.learn(s)

    def grow(self, level: int) -> None:
        """Fight in 松涛谷 and train until the sect arts reach `level`."""
        p = self.p
        stuck_at = -1
        while min(p.skills.get(s, 0) for s in SECT) < level:
            low = min(p.skills.get(s, 0) for s in BASICS + SECT)
            if exp_cap(p.exp) > low and p.exp != stuck_at:
                before = sum(p.skills.values())
                self.train_sect()
                if sum(p.skills.values()) == before:
                    stuck_at = p.exp
            else:
                prey = "leopard" if any(m.npc.id == "leopard" for m in self.g.mobs.values()
                                        if m.room == "pine_valley" and m.alive) else "shanxiao"
                self.hunt("pine_valley", prey)
                self.do("eat shanshen") if p.hp < p.max_hp // 2 and "shanshen" in p.inventory else None

    def chapter2(self) -> None:
        self.goto("main_hall")
        self.do("ask master 云岫令")
        self.goto("bandit_back")
        self.do("get all")
        self.goto("main_hall")
        self.do("ask master 密信")
        while not self.has("kill:yexiao_spy"):
            self.ready()
            self.goto("ruined_temple")
        self.grow(34)
        while not self.has("kill:guimian"):
            self.ready()
            self.goto("xixin_cliff")
            if not self.has("kill:guimian"):
                self.grow(min(self.p.skills[s] for s in SECT) + 3)
        self.goto("xixin_cliff")
        self.do("get all")
        self.goto("tingsong_cave")
        for s in SECRET:
            self.learn(s)
        self.do("enable sword wuxin_sword")
        self.do("enable parry wuxin_sword")
        self.do("enable force zhihuan")
        self.goto("main_hall")
        self.do("ask master 夜枭堂")
        self.goto("ferry")
        self.do("ask ferryman 江陵")

    # ---------- chapter 3: 天枢剑宫 ----------

    def train_ch3(self) -> None:
        """Basics from the best teacher open to the bot, the secret arts from the stone wall."""
        self.goto("jg_guests" if self.has("jg_guest") else "sword_yard")
        for s in BASICS:
            self.learn(s)
        self.goto("tingsong_cave")
        for s in SECRET:
            self.learn(s)

    def grow3(self, level: int) -> None:
        """Fight the river bandits and train until the secret arts reach `level`."""
        p = self.p
        stuck_at = -1
        while min(p.skills.get(s, 0) for s in SECRET) < level:
            low = min(p.skills.get(s, 0) for s in BASICS + SECRET)
            if exp_cap(p.exp) > low and p.exp != stuck_at:
                before = sum(p.skills.values())
                self.train_ch3()
                if sum(p.skills.values()) == before:
                    stuck_at = p.exp
            else:
                self.rest(0.9)                 # the bandits attack on sight
                self.hunt("reeds", "shuifei")

    def ready3(self) -> None:
        """Medicine from 济世堂 (紫金丹 if there is the money), then full health and neili."""
        p = self.p
        need = min(2 - p.inventory.get("zijin_dan", 0), p.money // 100)
        if need > 0:
            self.buy("jl_pharmacy", "zijin_dan", need)
        need = 4 - p.inventory.get("zijin_dan", 0) - p.inventory.get("jinchuang", 0)
        if need > 0:
            self.buy("jl_pharmacy", "jinchuang", need)
        self.rest(1.0)
        self.meditate()

    def beat(self, room: str, npc: str) -> None:
        """Get ready, go and fight `npc` until it is beaten, training in between."""
        while not self.has(f"kill:{npc}"):
            self.ready3()
            self.hunt(room, npc)
            if not self.has(f"kill:{npc}"):
                self.grow3(min(self.p.skills[s] for s in SECRET) + 3)

    def chapter3(self) -> None:
        self.goto("jl_dock")
        self.goto("jl_tavern")
        self.do("ask storyteller 天枢剑宫")
        self.do("ask storyteller 双剑")
        self.goto("jg_gate")
        self.do("ask jg_gatekeeper 夜枭令")
        self.goto("jg_hall")
        self.do("ask peiheng 夜枭堂")
        self.beat("jg_yard", "qinzhao")
        self.goto("jg_hall")
        self.do("ask peiheng 试剑")
        self.goto("jl_bank")
        self.do("ask yufu 黑船")
        self.beat("black_ship", "yexiao_captain")
        self.do("get all")
        self.goto("jg_yard")
        while not self.has("ch3_qz_confess"):     # the waist token is his
            self.do("ask qinzhao 腰牌")
            if not self.has("ch3_qz_confess"):
                self.tick()                       # beaten in sparring a while ago: wait for him
        self.goto("jg_hall")
        self.do("ask peiheng 龙光剑谱")

    # ---------- chapter 4: 大觉禅寺 ----------

    def practice(self, skill: str) -> None:
        """Practise an enabled art until the basic skill, experience or 精神 says stop."""
        while True:
            out = self.do(f"practice {skill} 50")
            if not any("精神不济" in t or "内力不够" in t for t in out):
                return
            self.rest()
            self.meditate()

    def train_ch4(self) -> None:
        """Basics from the palace elder (and, once trusted, the temple's 戒律院), the secret
        arts from the stone wall, then practice for what no teacher gives."""
        self.goto("jg_guests")
        for s in BASICS:
            self.learn(s)
        if self.has("ch4_proof"):
            self.goto("dj_jielv")
            for s in ("basic_parry", "basic_force"):
                self.learn(s)
        self.goto("tingsong_cave")
        for s in SECRET:
            self.learn(s)
            self.practice(s)

    def grow4(self, level: int) -> None:
        """Fight the horse bandits and train until the secret arts reach `level`, keeping
        enough silver for medicine before the next try."""
        p = self.p
        stuck_at = -1
        while min(p.skills.get(s, 0) for s in SECRET) < level:
            low = min(p.skills.get(s, 0) for s in BASICS + SECRET)
            if exp_cap(p.exp) > low and p.exp != stuck_at and p.money >= 400:
                before = sum(p.skills.values())
                self.train_ch4()
                if sum(p.skills.values()) == before:
                    stuck_at = p.exp
            else:
                self.rest(0.9)                 # the bandits attack on sight
                self.hunt("bd_ridge", "mafei")

    def gear_up(self) -> None:
        """Better armor and sword from 江陵's 百炼坊 once there is the silver."""
        p = self.p
        for item, slot, cmd in (("chain_armor", "armor", "wear"), ("fine_sword", "weapon", "wield")):
            if getattr(p, slot) != item and p.money >= self.g.world.items[item].value + 200:
                self.buy("jl_smithy", item)
                self.do(f"{cmd} {item}")

    def ready4(self) -> None:
        p = self.p
        self.gear_up()
        need = min(2 - p.inventory.get("zijin_dan", 0), p.money // 100)
        if need > 0:
            self.buy("hy_inn", "zijin_dan", need)
        need = 4 - p.inventory.get("zijin_dan", 0) - p.inventory.get("jinchuang", 0)
        if need > 0:
            self.buy("hy_inn", "jinchuang", need)
        self.rest(1.0)
        self.meditate()

    def beat4(self, room: str, npc: str) -> None:
        while not self.has(f"kill:{npc}"):
            self.ready4()
            self.brave = True
            self.hunt(room, npc)
            self.brave = False
            if not self.has(f"kill:{npc}"):
                self.grow4(min(self.p.skills[s] for s in SECRET) + 3)

    def chapter4(self) -> None:
        self.goto("jg_hall")
        self.do("ask peiheng 北上")
        self.goto("bd_teahouse")
        self.do("ask chuyuan 报信")
        self.goto("dj_gate")
        self.do("ask zhike 夜枭堂")
        self.goto("dj_hall")
        self.do("ask jiankong 夜枭堂")
        self.goto("dj_yard")
        self.do("ask shami 挂单僧")
        self.goto("dj_kitchen")
        self.do("ask fantou 挂单僧")
        if self.weak_spots:
            self.goto("hy_inn")
            self.do("ask langzhong 药酒")        # 寒山客's old wound
        self.beat4("dj_pagoda", "juefei")
        self.do("get all")
        self.goto("dj_hall")
        self.do("ask jiankong 密令")
        self.beat4("dj_cave", "hanshanke")
        self.do("get all")
        self.do("ask abbot 夜枭堂")
        # 寺中之灯: one clue inside the temple, one outside, then the choice
        self.goto("dj_yard")
        self.do("ask shami 灯")
        self.goto("hy_tavern")
        self.do("ask jiubao 和尚")
        self.goto("dj_gate")
        self.do("ask zhike 灯")
        self.do("reply 2" if self.mercy else "reply 1")
        if self.mercy:
            self.do("reply 1")
        self.goto("dj_cave")
        self.do("ask abbot 灯")

    # ---------- chapter 5: 临川谢家 ----------

    def gear_up5(self) -> None:
        """临川's 铁器铺 sells better armor and a better sword."""
        p = self.p
        for item, slot, cmd in (("qinglin_armor", "armor", "wear"), ("qiushui_sword", "weapon", "wield")):
            if getattr(p, slot) != item and p.money >= self.g.world.items[item].value + 300:
                self.buy("lc_smithy", item)
                self.do(f"{cmd} {item}")

    def train_ch5(self) -> None:
        """As in chapter 4, and a guest of the 谢 family also learns from their coach."""
        self.train_ch4()
        if self.has("ch5_guest"):
            self.goto("xie_yard")
            for s in BASICS:
                self.learn(s)

    def grow5(self, level: int) -> None:
        """Fight 夜枭堂's men in the bamboo wood (or, on the owl road, the 谢 family's night
        watch) and train until the secret arts reach `level`."""
        p = self.p
        room, npc = ("xie_garden", "xie_patrol") if self.has("ch5_owl_task") else ("lc_woods", "owl_minion")
        stuck_at = -1
        while min(p.skills.get(s, 0) for s in SECRET) < level:
            low = min(p.skills.get(s, 0) for s in BASICS + SECRET)
            if exp_cap(p.exp) > low and p.exp != stuck_at and p.money >= 600:
                before = sum(p.skills.values())
                self.train_ch5()
                if sum(p.skills.values()) == before:
                    stuck_at = p.exp
            else:
                self.rest(0.9)
                self.hunt(room, npc)

    def ready5(self) -> None:
        p = self.p
        self.gear_up5()
        need = min(2 - p.inventory.get("zijin_dan", 0), p.money // 100)
        if need > 0:
            self.buy("lc_pharmacy", "zijin_dan", need)
        need = 4 - p.inventory.get("zijin_dan", 0) - p.inventory.get("jinchuang", 0)
        if need > 0:
            self.buy("lc_pharmacy", "jinchuang", need)
        self.rest(1.0)
        self.meditate()

    def beat5(self, npc: str) -> None:
        while not self.has(f"kill:{npc}"):
            self.ready5()
            self.brave = True
            self.hunt("xie_shrine", npc)
            self.brave = False
            if not self.has(f"kill:{npc}"):
                self.grow5(min(self.p.skills[s] for s in SECRET) + 3)

    def chapter5(self) -> None:
        self.goto("main_hall")
        self.do("ask master 谢家")                     # 师父的旧友: the tassel
        self.goto("lc_dock")
        if self.has("item:abbot_letter"):             # 正道
            self.goto("xie_gate")
            self.do("ask menfang 拜帖")
            self.goto("xie_inner")
            self.do("ask taijun 方丈")
            self.goto("xie_hall")
            self.do("ask xie_shouli 夜枭堂")
            self.goto("xie_garden")
            self.do("ask huajiang 老梅")
            self.goto("xie_inner")
            self.do("ask su_e 信")
            self.do("ask taijun 梅花")
        else:                                         # 夜枭
            self.goto("lc_river")
            self.do("ask shaopo 枭羽")
            self.goto("lc_boat")
            self.do("ask smt_boat 枭羽")
            self.goto("lc_farm")
            self.do("ask zhuangtou 枭羽")
            self.goto("lc_boat")
            self.do("ask smt_boat 口信")
            self.goto("xie_inner")
            self.do("ask taijun 口信")
            self.goto("lc_boat")
            self.do("ask smt_boat 复命")
        self.beat5("smt")
        self.beat5("yebo")
        self.goto("xie_inner")
        self.do("ask taijun 守真")
        self.do("reply 1")
        if self.has("item:xiao_feather"):
            self.goto("lc_hold")
            self.do("get all")

    # ---------- chapter 6: 夜半钟声 ----------

    def reach(self, dest: str) -> None:
        """Walk to dest, fighting whoever stands in the way; when knocked out, grow and try again."""
        while self.p.room != dest:
            deaths = self.deaths
            self.rest(1.0)
            self.meditate()
            self.goto(dest)
            if self.deaths > deaths:
                self.grow6(self.basic_level() + 3)

    def basic_level(self) -> int:
        return min(self.p.skills.get(s, 0) for s in BASICS)

    def grow6(self, level: int) -> None:
        """Fight 夜枭堂's boatmen on the shoal and train until the basic skills reach `level`
        (the arts in use grow with them; 燕归云 may have taken the place of the secret arts)."""
        p = self.p
        stuck_at = -1
        while self.basic_level() < level:
            low = min(p.skills.get(s, 0) for s in BASICS + SECRET)
            if exp_cap(p.exp) > low and p.exp != stuck_at and p.money >= 600:
                before = sum(p.skills.values())
                self.train_ch5()
                if sum(p.skills.values()) == before:
                    stuck_at = p.exp
            else:
                self.rest(0.9)
                self.hunt("fq_shoal", "fq_diver")

    def ready6(self) -> None:
        p = self.p
        need = min(2 - p.inventory.get("zijin_dan", 0), p.money // 100)
        if need > 0:
            self.buy("fq_inn", "zijin_dan", need)
        need = 4 - p.inventory.get("zijin_dan", 0) - p.inventory.get("jinchuang", 0)
        if need > 0:
            self.buy("fq_inn", "jinchuang", need)
        self.rest(1.0)
        self.meditate()

    def chapter6(self, ending: int = 1) -> None:
        self.goto("lc_dock")
        self.goto("fq_shop")
        self.do("ask zhong_shop 谢守真")
        self.goto("fq_bridge")
        self.do("ask yuweng 渔火")                     # 渔火: the fisherman's son
        self.reach("hz_tower")                         # the bell keepers
        self.goto("hz_vault")
        self.do("ask shouzhen 经阁")
        self.do("ask ashui 爹")
        self.reach("fq_backroom")                      # the letters in 钟晚舟's cabinet
        self.goto("hz_vault")
        self.do("ask shouzhen 信")
        self.do("ask shouzhen 顾远山")                 # the old friends meet: 燕归云
        self.do("enable sword yanguiyun")
        self.do("enable parry yanguiyun")
        while not self.has("kill:sizhong"):
            self.ready6()
            self.brave = True
            self.hunt("hz_tower", "sizhong")
            self.brave = False
            if not self.has("kill:sizhong"):
                self.grow6(self.basic_level() + 3)
        self.goto("hz_vault")
        self.do("ask shouzhen 经阁")
        self.do(f"reply {ending}")
        self.goto("fq_bridge")
        self.do("ask yuweng 渔火")
