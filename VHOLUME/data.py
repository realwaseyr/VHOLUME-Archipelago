GAME = "VHOLUME"
MEDALS = ["Bronze", "Silver", "Gold", "Author"]


def _table(text):
    return {name: int(sec) for name, sec in (entry.split(":") for entry in text.split())}


# Level code -> author time in seconds (community wiki values)
MAIN = _table("""racetrack00:27 conapt00:53 conapt04:66 conapt05:50 admin:24 conapt06:70 conapt08:43 conapt09:46
conaptend:56 sewers00:38 sewers01:56 roseau00:35 dreamland:48 laciudadbaja:47 mechanisms01:46 mechanisms02:65
vestiges:27 jungle01:57 jungle02:40 dam:62 openoffice00:23 showers00:37 foire:80 joan00:41 mucuslife00:77
mucuslife01:72 windfarm00:78 openoffice01:43 apogee00:62 apogee01:47 apogee02:74""")
BSIDES = _table("""atago:35 conapt00_inbounds:54 og_conapt:12 conapt05_lightsout:39 easylife06:33 ozempic01:23
ozempic06:24 ozempic08:25 pirouette:16 portokalopita02:27 sewers02:18 daurade:30 tsukuba:24 bajareverse:49
mechanisms03:25 knopf:18 fragment:17 kreedz:42 afterwork00:42 gironstraat:30 dhust02:23 jetboil00:153
nightlife:22 garbek00:25 mucuslife03:78 mucuslife07:66 windpipe:16 streetlife00:32 streetlife01:26
streetlife02:29 streetlife03:27""")
LEVELS = {**MAIN, **BSIDES}

BASE_ID = 7_480_000
FILLER = "Ministry Paperwork"
def item_name(level):
    return f"Level Unlock - B-Side: {level}" if level in BSIDES else f"Level Unlock - {level}"


ITEM_IDS = {item_name(lv): BASE_ID + i for i, lv in enumerate(LEVELS)}
ITEM_IDS[FILLER] = BASE_ID + 999
# option name -> (item name, the word the mod knows it by)
TRAPS = {
    "slow_trap": ("Trap - Slow-Mo", "slow"),
    "restart_trap": ("Trap - Restart", "restart"),
    "kick_trap": ("Trap - Kick to Menu", "kick"),
    "speed_trap": ("Trap - Speed Up", "speed"),
    "gravity_trap": ("Trap - Low Gravity", "gravity"),
    "view_trap": ("Trap - Field of View", "view"),
}
TRAP_KINDS = {BASE_ID + 900 + i: kind for i, (_, kind) in enumerate(TRAPS.values())}
ITEM_IDS.update({name: BASE_ID + 900 + i for i, (name, _) in enumerate(TRAPS.values())})


def checks(level, highest=3):
    """Finish checks of a level, easiest first. B-Sides have no developer medals:
    they get Finish, Gold (Author time + B_SIDE_GOLD seconds) and Author."""
    if level in BSIDES:
        return ["Finish"] + MEDALS[2:highest + 1]
    return MEDALS[:highest + 1]


B_SIDE_GOLD = 10
LOCATION_IDS = {f"{lv} - {m}": BASE_ID + 1000 + i * 4 + MEDALS.index(m)
                for i, lv in enumerate(LEVELS) for m in checks(lv) if m in MEDALS}
LOCATION_IDS.update({f"{lv} - Finish": BASE_ID + 3000 + i for i, lv in enumerate(BSIDES)})
LOCATION_IDS.update({f"{lv} - Pickup": BASE_ID + 2000 + i for i, lv in enumerate(MAIN)})

# Bronze, Silver, Gold in seconds, read from the game's leaderboard panel.
MEDAL_TIMES = {
    "racetrack00": (55.15, 45.65, 38.75),
    "conapt00": (116.55, 110.699, 100.7),
    "conapt04": (111.049, 96.449, 87.349),
    "conapt05": (97.0, 77.949, 69.349),
    "admin": (50.85, 44.4, 36.65),
    "conapt06": (133.4, 115.35, 103.2),
    "conapt08": (98.949, 87.65, 76.7),
    "conapt09": (89.449, 77.7, 66.65),
    "conaptend": (99.0, 79.4, 70.0),
    "sewers00": (70.449, 59.2, 55.0),
    "sewers01": (88.3, 74.3, 65.9),
    "roseau00": (73.249, 56.75, 44.95),
    "dreamland": (90.349, 75.1, 68.65),
    "laciudadbaja": (88.1, 70.7, 58.1),
    "mechanisms01": (102.8, 89.8, 78.1),
    "mechanisms02": (139.6, 114.2, 90.15),
    "vestiges": (73.349, 61.0, 52.3),
    "jungle01": (117.449, 89.05, 76.3),
    "jungle02": (75.5, 64.8, 56.15),
    "dam": (100.849, 84.05, 71.9),
    "openoffice00": (52.05, 44.95, 31.75),
    "showers00": (55.65, 48.35, 40.5),
    "foire": (154.449, 131.75, 116.35),
    "joan00": (85.3, 70.15, 61.3),
    "mucuslife00": (161.249, 142.899, 121.699),
    "mucuslife01": (145.649, 125.2, 106.3),
    "windfarm00": (120.95, 108.55, 94.0),
    "openoffice01": (93.249, 69.7, 56.4),
    "apogee00": (118.8, 110.8, 87.4),
    "apogee01": (79.5, 71.9, 63.5),
    "apogee02": (100.9, 94.449, 83.55),
}
