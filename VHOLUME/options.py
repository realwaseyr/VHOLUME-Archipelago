from dataclasses import dataclass

from Options import Choice, DeathLink, DefaultOnToggle, OptionGroup, PerGameCommonOptions, Range, Toggle


class IncludeBSides(DefaultOnToggle):
    """Add as many B-Sides as there are main levels, each unlocked by its own item."""
    display_name = "Include B-Sides"


class LevelCount(Range):
    """How many main levels are in your seed. B-Sides are added on top."""
    display_name = "Main Level Count"
    range_start = 5
    range_end = 31
    default = 31


class StartingLevels(Range):
    """How many levels are unlocked at the start. Main levels and B-Sides are drawn from one pool,
    unless Separate Starting Pools is on, in which case this counts main levels only."""
    display_name = "Starting Levels"
    range_start = 1
    range_end = 10
    default = 3


class SeparateStartingPools(Toggle):
    """Choose starting main levels and starting B-Sides separately instead of from one mixed pool."""
    display_name = "Separate Starting Pools"


class StartingBSides(Range):
    """B-Sides unlocked at the start. Only used when Separate Starting Pools is on."""
    display_name = "Starting B-Sides"
    range_start = 0
    range_end = 10
    default = 0


class HighestMedal(Choice):
    """Hardest medal that has a check. Lower medals are always checks too.
    B-Sides instead have Finish, Gold (Author time + 10 seconds) and Author."""
    display_name = "Highest Medal Check"
    option_bronze = 0
    option_silver = 1
    option_gold = 2
    option_author = 3
    default = 3


class Goal(Choice):
    """Unlock and beat every level in your seed with at least this medal.
    All Author adds Author checks even if Highest Medal Check is set lower."""
    display_name = "Goal"
    option_all_gold = 2
    option_all_author = 3
    default = 2


class ExcludeAuthor(Toggle):
    """Never place progression or useful items on Author checks."""
    display_name = "No Progression on Author Times"


class TrapPercentage(Range):
    """What share of the Ministry Paperwork filler is replaced by traps. 0 means no traps."""
    display_name = "Trap Percentage"
    range_start = 0
    range_end = 100
    default = 0


class SlowTrap(DefaultOnToggle):
    """Slow motion for 20 seconds. The run timer keeps going."""
    display_name = "Slow-Mo Trap"


class RestartTrap(DefaultOnToggle):
    """Reloads the level you are playing."""
    display_name = "Restart Trap"


class KickTrap(DefaultOnToggle):
    """Sends you back to the level select."""
    display_name = "Kick to Menu Trap"


class SpeedTrap(DefaultOnToggle):
    """Much faster acceleration and top speed for 20 seconds."""
    display_name = "Speed Up Trap"


class GravityTrap(DefaultOnToggle):
    """The gravity easter egg's low gravity for 20 seconds."""
    display_name = "Low Gravity Trap"


class ViewTrap(DefaultOnToggle):
    """The narrowest field of view in the game for 20 seconds."""
    display_name = "Field of View Trap"


class DeathLinkAmnesty(Range):
    """How many of your deaths or resets it takes to send one DeathLink. 1 sends every one."""
    display_name = "Deaths Per DeathLink"
    range_start = 1
    range_end = 100
    default = 10


@dataclass
class VholumeOptions(PerGameCommonOptions):
    include_b_sides: IncludeBSides
    level_count: LevelCount
    starting_levels: StartingLevels
    separate_starting_pools: SeparateStartingPools
    starting_b_sides: StartingBSides
    highest_medal: HighestMedal
    goal: Goal
    exclude_author_progression: ExcludeAuthor
    trap_percentage: TrapPercentage
    slow_trap: SlowTrap
    restart_trap: RestartTrap
    kick_trap: KickTrap
    speed_trap: SpeedTrap
    gravity_trap: GravityTrap
    view_trap: ViewTrap
    death_link: DeathLink
    death_link_amnesty: DeathLinkAmnesty


option_groups = [
    OptionGroup("Levels", [IncludeBSides, LevelCount, StartingLevels,
                           SeparateStartingPools, StartingBSides]),
    OptionGroup("Medals and Goal", [HighestMedal, Goal, ExcludeAuthor]),
    OptionGroup("DeathLink", [DeathLink, DeathLinkAmnesty]),
    OptionGroup("Traps", [TrapPercentage, SlowTrap, RestartTrap, KickTrap, SpeedTrap, GravityTrap, ViewTrap]),
]
