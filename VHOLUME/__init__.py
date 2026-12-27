from BaseClasses import Item, ItemClassification, Location, LocationProgressType, Region, Tutorial
from worlds.AutoWorld import WebWorld, World
from worlds.LauncherComponents import Component, Type, components, launch_subprocess

from .data import BSIDES, FILLER, GAME, ITEM_IDS, LOCATION_IDS, MAIN, TRAPS, checks, item_name
from .options import VholumeOptions, option_groups


def run_client(*args: str):
    from .client import launch
    launch_subprocess(launch, name="VholumeClient", args=args)


components.append(Component("VHOLUME Client", func=run_client, component_type=Type.CLIENT,
                            game_name=GAME, supports_uri=True))


class VholumeItem(Item):
    game = GAME


class VholumeLocation(Location):
    game = GAME


class VholumeWeb(WebWorld):
    option_groups = option_groups
    tutorials = [Tutorial("Setup Guide", "How to set up VHOLUME.", "English", "setup_en.md",
                          "setup/en", ["Community"])]


class VholumeWorld(World):
    """VHOLUME is a first-person parkour game set in a brutalist city."""
    game = GAME
    web = VholumeWeb()
    options_dataclass = VholumeOptions
    options: VholumeOptions
    item_name_to_id = ITEM_IDS
    location_name_to_id = LOCATION_IDS

    def generate_early(self):
        self.mains = self.random.sample(list(MAIN), self.options.level_count.value)
        extra = self.random.sample(list(BSIDES), len(self.mains)) if self.options.include_b_sides else []
        self.levels = self.mains + extra
        count = self.options.starting_levels.value
        if self.options.separate_starting_pools:
            self.start = self.mains[:count] + extra[:self.options.starting_b_sides.value]
        else:
            self.start = self.random.sample(self.levels, min(count, len(self.levels)))
        self.goal_medal = self.options.goal.value
        self.highest = max(self.options.highest_medal.value, self.goal_medal)
        self.goal_count = len(self.levels)

    def create_item(self, name: str) -> VholumeItem:
        if name == FILLER:
            kind = ItemClassification.filler
        elif name in [trap for trap, _ in TRAPS.values()]:
            kind = ItemClassification.trap
        else:
            kind = ItemClassification.progression
        return VholumeItem(name, kind, ITEM_IDS[name], self.player)

    def create_regions(self):
        menu = Region("Menu", self.player, self.multiworld)
        self.multiworld.regions.append(menu)
        for level in self.levels:
            region = Region(level, self.player, self.multiworld)
            self.multiworld.regions.append(region)
            menu.connect(region, rule=lambda state, n=item_name(level): state.has(n, self.player))
            if level in MAIN:
                pickup = f"{level} - Pickup"
                region.locations.append(VholumeLocation(self.player, pickup, LOCATION_IDS[pickup], region))
            for medal in checks(level, self.highest):
                name = f"{level} - {medal}"
                location = VholumeLocation(self.player, name, LOCATION_IDS[name], region)
                if medal == "Author" and self.options.exclude_author_progression:
                    location.progress_type = LocationProgressType.EXCLUDED
                region.locations.append(location)

    def create_items(self):
        for level in self.start:
            self.multiworld.push_precollected(self.create_item(item_name(level)))
        pool = [self.create_item(item_name(lv)) for lv in self.levels if lv not in self.start]
        total = sum(len(checks(lv, self.highest)) for lv in self.levels) + len(self.mains)
        spare = total - len(pool)
        enabled = [name for option, (name, _) in TRAPS.items() if getattr(self.options, option)]
        traps = spare * self.options.trap_percentage.value // 100 if enabled else 0
        pool += [self.create_item(self.random.choice(enabled)) for _ in range(traps)]
        pool += [self.create_item(FILLER) for _ in range(spare - traps)]
        self.multiworld.itempool += pool

    def set_rules(self):
        names = [item_name(lv) for lv in self.levels]
        self.multiworld.completion_condition[self.player] = lambda state: sum(
            state.has(n, self.player) for n in names) >= self.goal_count

    def get_filler_item_name(self) -> str:
        return FILLER

    def fill_slot_data(self):
        return {"levels": self.levels, "highest_medal": self.highest,
                "goal_medal": self.goal_medal, "goal_count": self.goal_count,
                "death_link": bool(self.options.death_link),
                "death_link_amnesty": self.options.death_link_amnesty.value}
