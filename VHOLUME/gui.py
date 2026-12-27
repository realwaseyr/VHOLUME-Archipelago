from kivy.clock import Clock
from kivy.graphics import Color, Rectangle
from kivy.metrics import dp
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.uix.scrollview import ScrollView

from .data import LOCATION_IDS, LEVELS, MAIN, MEDALS, checks

MEDAL_COLORS = ["e08a4a", "d5dbe3", "ffd23f", "5cf2a0"]
GREY = "5b6478"


def color_of(check):
    return MEDAL_COLORS[MEDALS.index(check)] if check in MEDALS else "ffffff"


class Text(Label):
    """A left-aligned label that grows to fit its text."""

    def __init__(self, size=15, **kwargs):
        super().__init__(markup=True, font_size=dp(size), halign="left", size_hint_y=None, **kwargs)
        self.bind(width=lambda _, w: setattr(self, "text_size", (w, None)),
                  texture_size=lambda _, s: setattr(self, "height", s[1] + dp(6)))


class Tile(ButtonBehavior, Label):
    def __init__(self, color, **kwargs):
        super().__init__(markup=True, halign="center", font_size=dp(13), size_hint_y=None, height=dp(72), **kwargs)
        with self.canvas.before:
            Color(*color)
            back = Rectangle()
        self.bind(pos=lambda _, p: setattr(back, "pos", p),
                  size=lambda _, s: (setattr(back, "size", s), setattr(self, "text_size", s)))
        self.valign = "middle"


def column(**kwargs):
    box = BoxLayout(orientation="vertical", size_hint_y=None, **kwargs)
    box.bind(minimum_height=box.setter("height"))
    return box


class VholumeTab(ScrollView):
    def __init__(self, ctx, bridge, **kwargs):
        super().__init__(do_scroll_x=False, **kwargs)
        self.ctx, self.bridge = ctx, bridge
        self.selected, self.playing, self.shown = None, None, None
        self.body = column(padding=dp(14), spacing=dp(8))
        self.add_widget(self.body)
        Clock.schedule_interval(self.refresh, 0.5)
        self.refresh()

    def has(self, level, what):
        return LOCATION_IDS.get(f"{level} - {what}") in self.ctx.done()

    def select(self, level):
        self.selected = level
        self.refresh()

    def refresh(self, *_):
        data = self.ctx.seed_data
        connected = bool(self.ctx.server and self.ctx.slot is not None and data)
        try:
            playing = (self.bridge / "current.txt").read_text().strip()
        except OSError:
            playing = ""
        if playing != self.playing:
            self.playing, self.selected = playing, None  # follow the game
        state = None
        if connected:
            state = (frozenset(self.ctx.unlocked()), frozenset(self.ctx.done()), self.selected, playing,
                     str(self.ctx.times), tuple(data["levels"]), self.ctx.mod_running(), self.ctx.deaths)
        if state == self.shown and self.body.children:
            return
        self.shown = state
        self.body.clear_widgets()
        if not connected:
            self.body.add_widget(Label(text="Please connect to an Archipelago server first to view this tab.",
                                       font_size=dp(18), size_hint_y=None, height=dp(90)))
            return
        self.build_info(data)
        self.build_grid("Main Levels", [lv for lv in data["levels"] if lv in MAIN])
        self.build_grid("B-Sides", [lv for lv in data["levels"] if lv not in MAIN])

    def build_info(self, data):
        levels, unlocked = data["levels"], self.ctx.unlocked()
        goal = MEDALS[data["goal_medal"]]
        beaten = sum(self.has(lv, goal) for lv in levels)
        mains = [lv for lv in levels if lv in MAIN]
        self.body.add_widget(Text(26, text="[b]Game Information[/b]"))
        status = "[color=5cf2a0]running[/color]" if self.ctx.mod_running() \
            else "[color=ff6b6b]not detected[/color] (start VHOLUME, or type /install)"
        self.body.add_widget(Text(text=(
            f"[b]Game mod:[/b] {status}\n"
            f"[b]Goal:[/b] {goal} or better on every level: [color=5cf2a0]{beaten}[/color] of {data['goal_count']}\n"
            f"[b]Levels unlocked:[/b] {len(unlocked)} of {len(levels)}\n"
            f"[b]Pickups sent:[/b] {sum(self.has(lv, 'Pickup') for lv in mains)} of {len(mains)}")))

        if data.get("death_link"):
            self.body.add_widget(Text(text=f"[b]DeathLink:[/b] {self.ctx.deaths} of "
                                           f"{data['death_link_amnesty']} deaths or resets until the next one is sent"))

        level = self.selected or (self.playing if self.playing in levels else None)
        if not level:
            note = "This level is not included in this seed." if self.playing in LEVELS \
                else "Start a level, or click one below."
            self.body.add_widget(Text(20, text=f"[b]No level selected[/b]\n[size={int(dp(14))}]{note}[/size]"))
            return
        where = "Now playing" if level == self.playing else "Selected"
        status = "Unlocked" if level in unlocked else "[color=ff6b6b]Locked[/color]"
        lines = [f"[b]{where}: {level}[/b]  ({status})"]
        for medal in checks(level):
            seconds = self.ctx.times[level].get(medal.lower())
            time = f"{int(seconds // 60)}:{seconds % 60:06.3f}" if seconds else "any time"
            mark = "  - sent" if self.has(level, medal) else ""
            lines.append(f"[color={color_of(medal)}]{medal}[/color]: {time}{mark}")
        if level in MAIN:
            lines.append("Pickup: " + ("sent" if self.has(level, "Pickup") else "not sent"))
        self.body.add_widget(Text(text="\n".join(lines)))

    def build_grid(self, title, levels):
        if not levels:
            return
        self.body.add_widget(Text(22, text=f"[b]{title}[/b]"))
        grid = GridLayout(spacing=dp(8), size_hint_y=None, cols=5)
        grid.bind(minimum_height=grid.setter("height"),
                  width=lambda g, w: setattr(g, "cols", max(2, int(w // dp(150)))))
        unlocked = self.ctx.unlocked()
        for level in levels:
            is_open = level in unlocked
            marks = " ".join(f"[color={color_of(m) if self.has(level, m) else GREY}]{m[0]}[/color]"
                             for m in checks(level, self.ctx.seed_data["highest_medal"]))
            if level in MAIN:
                marks += f"   [color={'6fc3ff' if self.has(level, 'Pickup') else GREY}]P[/color]"
            name = f"[b]{level}[/b]" if is_open else f"[color={GREY}]{level}\nLOCKED[/color]"
            color = (0.35, 0.3, 0.1, 1) if level == self.playing else \
                (0.09, 0.2, 0.4, 1) if is_open else (0.05, 0.07, 0.13, 1)
            tile = Tile(color, text=f"{name}\n{marks}", shorten=False)
            tile.bind(on_release=lambda _, lv=level: self.select(lv))
            grid.add_widget(tile)
        self.body.add_widget(grid)
