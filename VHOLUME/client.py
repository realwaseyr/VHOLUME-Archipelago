import asyncio
import json
import os
import time
from pathlib import Path

import Utils
from CommonClient import ClientCommandProcessor, CommonContext, get_base_parser, gui_enabled, logger, server_loop
from NetUtils import ClientStatus

from .install import find_game, has_ue4ss, install, install_ue4ss, resolve
from .data import (B_SIDE_GOLD, BSIDES, GAME, ITEM_IDS, LEVELS, LOCATION_IDS, MAIN, MEDAL_TIMES, MEDALS, TRAP_KINDS,
                   checks, item_name)

BRIDGE = Path(os.environ.get("VHOLUME_AP_DIR", Path.home() / "VholumeAP"))


def seconds(text: str) -> float:
    total = 0.0
    for part in text.split(":"):
        total = total * 60 + float(part)
    return total


def best_medal(time: float, limits: dict) -> int:
    """Index of the hardest medal earned, or -1."""
    return max((i for i, m in enumerate(MEDALS) if m.lower() in limits and time <= limits[m.lower()]), default=-1)


def medal_times(level: str) -> dict:
    author = LEVELS[level]
    if level in BSIDES:
        return {"gold": author + B_SIDE_GOLD, "author": author}
    return {"author": author, **dict(zip(("bronze", "silver", "gold"), MEDAL_TIMES[level]))}


class VholumeCommands(ClientCommandProcessor):
    def _cmd_install(self, *folder: str):
        """Install UE4SS if needed and the in-game mod. If the game is not found: /install D:\\...\\VHOLUME"""
        Utils.async_start(self.ctx.install_all(" ".join(folder)))

    def _cmd_maps(self):
        """Show which game map belongs to which level, as read by the mod."""
        try:
            for line in (BRIDGE / "maps.txt").read_text().splitlines():
                path, _, _, level = line.split("|")
                self.output(f"{level}: {path}")
        except (OSError, ValueError):
            self.output("No map list yet. Start VHOLUME with the client connected.")

    def _cmd_levels(self):
        """List levels, lock state and medals."""
        for level in self.ctx.seed_data.get("levels", []):
            done = [m for m in checks(level) if LOCATION_IDS[f"{level} - {m}"] in self.ctx.done()]
            state = "open  " if level in self.ctx.unlocked() else "LOCKED"
            if LOCATION_IDS.get(f"{level} - Pickup") in self.ctx.done():
                done.append("Pickup")
            self.output(f"{state} {level}: {', '.join(done) or '-'}")

    def _cmd_finish(self, level: str = "", time: str = ""):
        """Report a run: /finish conapt00 1:02.5"""
        try:
            self.ctx.run_finished(level, seconds(time))
        except ValueError:
            self.output("Usage: /finish <level> <seconds or m:ss>")

    def _cmd_medal(self, level: str = "", medal: str = ""):
        """Report a medal directly: /medal conapt00 gold (B-Sides: finish, gold or author)"""
        names = [m.lower() for m in MEDALS]
        if medal.lower() in names or medal.lower() == "finish":
            self.ctx.award(level, names.index(medal.lower()) if medal.lower() in names else -1)
        else:
            self.output("Usage: /medal <level> <finish|bronze|silver|gold|author>")

    def _cmd_trap(self, kind: str = ""):
        """Try a trap on yourself: /trap slow (restart, kick, speed, gravity, view)"""
        if kind not in TRAP_KINDS.values():
            self.output("Usage: /trap <" + "|".join(TRAP_KINDS.values()) + ">")
            return
        self.ctx.test_traps.append((f"test#{time.time()}", kind))
        self.ctx.write_state()

    def _cmd_pickup(self, level: str = ""):
        """Report a main level's pickup: /pickup jungle01"""
        self.ctx.pickup(level)


class VholumeContext(CommonContext):
    game = GAME
    items_handling = 0b111
    command_processor = VholumeCommands

    def __init__(self, server, password):
        super().__init__(server, password)
        self.seed_data = {}
        self.state_stale = False
        BRIDGE.mkdir(parents=True, exist_ok=True)
        self.test_traps = []
        self.deaths = 0  # deaths and resets since the last DeathLink sent
        try:
            self.used_traps = set(json.loads((BRIDGE / "traps_used.json").read_text()))
        except (OSError, ValueError, TypeError):
            self.used_traps = set()
        self.times = {lv: medal_times(lv) for lv in LEVELS}

    async def install_all(self, folder: str = ""):
        """/install: download UE4SS if it is missing, then add the mod."""
        win64 = resolve(folder) if folder else find_game()
        if win64 and not has_ue4ss(win64):
            logger.info("Downloading UE4SS 4.0.0 from its official GitHub page (about 9 MB)...")
            try:
                logger.info(await asyncio.to_thread(install_ue4ss, win64))
            except Exception as error:  # network, disk or a running game: report it, keep the client up
                logger.warning(f"Could not install UE4SS: {error}")
                return
        self.install_mod(folder)

    def install_mod(self, folder: str = ""):
        win64 = resolve(folder) if folder else find_game()
        if not win64:
            logger.warning("VHOLUME was not found. Type /install followed by the game folder path.")
            return
        try:
            logger.info(install(win64))
        except OSError as error:
            logger.warning(f"Could not install the mod: {error}. Close VHOLUME and try /install again.")

    def mod_running(self) -> bool:
        try:
            return time.time() - (BRIDGE / "heartbeat.txt").stat().st_mtime < 10
        except OSError:
            return False

    async def server_auth(self, password_requested: bool = False):
        if password_requested and not self.password:
            await super().server_auth(password_requested)
        await self.get_username()
        await self.send_connect(game=GAME)

    def on_package(self, cmd: str, args: dict):
        if cmd == "Connected":
            self.seed_data = args["slot_data"]
            self.deaths = 0
            Utils.async_start(self.update_death_link(bool(self.seed_data.get("death_link"))))
            (BRIDGE / "finishes.txt").write_text("")
            (BRIDGE / "current.txt").unlink(missing_ok=True)
        if cmd in ("Connected", "ReceivedItems"):
            self.write_state()

    def unlocked(self) -> set:
        ids = {item.item for item in self.items_received}
        return {lv for lv in self.seed_data.get("levels", []) if ITEM_IDS[item_name(lv)] in ids}

    def done(self) -> set:
        return set(self.checked_locations) | set(self.locations_checked)

    def on_deathlink(self, data: dict):
        super().on_deathlink(data)
        # The mod restarts the level if you are playing one; a stale time stamp is ignored.
        (BRIDGE / "death.txt").write_text(f"{int(time.time())}|{data.get('time', 0)}\n")

    def died(self, level: str):
        """The mod saw a death or reset."""
        if not self.seed_data.get("death_link") or level not in self.unlocked():
            return
        self.deaths += 1
        needed = self.seed_data["death_link_amnesty"]
        if self.deaths >= needed:
            self.deaths = 0
            name = self.player_names.get(self.slot, "A VHOLUME runner")
            count = "died or reset" if needed == 1 else f"died or reset {needed} times"
            Utils.async_start(self.send_death(f"{name} {count} on {level}."))

    def pending_traps(self) -> list:
        """(key, kind) for each trap received and not yet used. The key survives reconnects."""
        seed = f"{getattr(self, 'seed_name', '')}#{self.slot}"
        received = [(f"{seed}#{index}", TRAP_KINDS[item.item])
                    for index, item in enumerate(self.items_received) if item.item in TRAP_KINDS]
        return [(key, kind) for key, kind in received + self.test_traps if key not in self.used_traps]

    def write_traps(self):
        temp = BRIDGE / "traps.tmp"
        temp.write_text("".join(f"{key}|{kind}\n" for key, kind in self.pending_traps()))
        try:
            temp.replace(BRIDGE / "traps.txt")
        except PermissionError:  # the game is reading it; watch_game retries
            self.state_stale = True

    def write_state(self):
        if self.seed_data:
            open_levels = self.unlocked()
            temp = BRIDGE / "state.tmp"
            temp.write_text("".join(f"{lv}|{int(lv in open_levels)}\n" for lv in LEVELS))
            try:
                temp.replace(BRIDGE / "state.txt")
                self.state_stale = False
            except PermissionError:  # the game is reading it; watch_game retries
                self.state_stale = True
            self.write_traps()

    def pickup(self, level: str):
        if level not in MAIN or level not in self.unlocked():
            logger.info(f"No pickup to send: {level} is locked, not in this seed, or a B-Side.")
            return
        location = LOCATION_IDS[f"{level} - Pickup"]
        if location in self.done():
            logger.debug(f"{level}: pickup was already sent")
            return
        self.locations_checked.add(location)
        Utils.async_start(self.send_msgs([{"cmd": "LocationChecks", "locations": [location]}]))
        logger.debug(f"{level}: pickup sent")

    def level_opened(self, level: str):
        if level == "mainmenu" or not self.seed_data:
            return
        if level not in LEVELS:
            logger.debug(f"Opened a map the client does not recognise: {level}. Send maps.txt from {BRIDGE}")
        elif level not in self.seed_data["levels"]:
            logger.debug(f"Opened {level} (not in this seed)")
        else:
            logger.debug(f"Opened {level} ({'unlocked' if level in self.unlocked() else 'LOCKED'})")

    def handle_line(self, line: str):
        """A line from the mod: level|pickup, level|time, or level|times|... (not needed, times are built in)."""
        level, value, *_ = line.split("|")
        if value == "trapdone":  # the first field is the trap's key
            self.used_traps.add(level)
            (BRIDGE / "traps_used.json").write_text(json.dumps(sorted(self.used_traps)))
            self.write_traps()
            return
        if value == "death":
            self.died(level)
            return
        if value == "times":
            return
        if value == "pickup":
            self.pickup(level)
        elif float(value) > 0:
            self.run_finished(level, float(value))
        elif level in BSIDES:  # finishing counts even if the time could not be read
            self.award(level, -1)
        else:
            logger.info(f"Could not read your time on {level}. Report it with /finish or /medal.")

    def run_finished(self, level: str, time: float):
        if level not in LEVELS:
            logger.info(f"Unknown level: {level}")
            return
        medal = best_medal(time, self.times[level])
        if medal >= 0 or level in BSIDES:
            self.award(level, medal)
        else:
            logger.debug(f"{level}: finished in {int(time // 60)}:{time % 60:06.3f}, no medal")

    def award(self, level: str, medal: int):
        """Send every check of the level up to this medal; -1 is just finishing."""
        if not self.seed_data or level not in self.unlocked():
            logger.info(f"{level} is locked, not in this seed, or you are not connected.")
            return
        top = min(medal, self.seed_data["highest_medal"])
        earned = [m for m in checks(level) if m == "Finish" or MEDALS.index(m) <= top]
        if not earned:
            return
        ids = {LOCATION_IDS[f"{level} - {m}"] for m in earned}
        self.locations_checked |= ids
        logger.debug(f"{level}: {MEDALS[medal] + ' medal' if medal >= 0 else 'finished'}")
        Utils.async_start(self.send_msgs([{"cmd": "LocationChecks", "locations": list(ids)}]))
        goal = MEDALS[self.seed_data["goal_medal"]]
        count = sum(LOCATION_IDS[f"{lv} - {goal}"] in self.done() for lv in self.seed_data["levels"])
        if count >= self.seed_data["goal_count"] and not self.finished_game:
            self.finished_game = True
            Utils.async_start(self.send_msgs([{"cmd": "StatusUpdate", "status": ClientStatus.CLIENT_GOAL}]))

    async def watch_game(self):
        path, read, running, opened = BRIDGE / "finishes.txt", 0, False, ""
        while not self.exit_event.is_set():
            if self.state_stale:
                self.write_state()
            if self.mod_running() != running:
                running = not running
                logger.debug("Game mod is running." if running else "Game mod stopped responding.")
            try:
                current = (BRIDGE / "current.txt").read_text().strip()
            except OSError:
                current = ""
            if current and current != opened:
                self.level_opened(current)
            opened = current
            try:
                lines = path.read_text().split("\n")[:-1]  # only complete lines
                if len(lines) < read:
                    read = 0
                for line in lines[read:]:
                    self.handle_line(line)
                read = len(lines)
            except FileNotFoundError:
                pass
            except ValueError:
                logger.warning("Skipped a bad line in finishes.txt")
                read += 1
            await asyncio.sleep(0.5)

    def make_gui(self):
        base = super().make_gui()
        from .gui import VholumeTab

        class VholumeManager(base):
            base_title = "Archipelago VHOLUME Client"

            def build(self):
                container = super().build()
                self.add_client_tab("VHOLUME", VholumeTab(self.ctx, BRIDGE))
                return container

        return VholumeManager


async def main(args):
    ctx = VholumeContext(args.connect, args.password)
    ctx.auth = args.name
    ctx.server_task = asyncio.create_task(server_loop(ctx), name="server loop")
    if gui_enabled:
        ctx.run_gui()
    ctx.run_cli()
    ctx.install_mod()
    (BRIDGE / "state.txt").unlink(missing_ok=True)
    (BRIDGE / "traps.txt").unlink(missing_ok=True)
    (BRIDGE / "death.txt").unlink(missing_ok=True)
    watcher = asyncio.create_task(ctx.watch_game())
    await ctx.exit_event.wait()
    await watcher
    (BRIDGE / "state.txt").unlink(missing_ok=True)  # releases the in-game locks
    (BRIDGE / "traps.txt").unlink(missing_ok=True)
    await ctx.shutdown()


def launch(*argv: str):
    parser = get_base_parser(description="VHOLUME Archipelago Client")
    parser.add_argument("--name", default=None)
    parser.add_argument("url", nargs="?")
    args = parser.parse_args(argv)
    if args.url:
        from urllib.parse import unquote, urlparse
        url = urlparse(args.url)
        args.connect = url.netloc.split("@")[-1]
        args.name = unquote(url.username or "") or args.name
        args.password = unquote(url.password or "") or args.password
    Utils.init_logging("VholumeClient", exception_logger="Client")
    asyncio.run(main(args))
