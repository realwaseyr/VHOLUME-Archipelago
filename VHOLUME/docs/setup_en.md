# VHOLUME Archipelago Setup
1. Put `VHOLUME.apworld` in Archipelago's `custom_worlds` folder, restart the Launcher, make a YAML in Options Creator, generate and host.
2. Close the game, open the VHOLUME Client and type `/install`. It downloads UE4SS 4.0.0 (the mod loader) if you do not have it, and adds the mod. If it cannot find the game, type `/install <game folder>`.
3. Connect the client, then start the game.

If something is not detected, check `ue4ss\UE4SS.log` for lines starting `[VholumeAP]`.
B-Sides open from their own items, not from pickups. They have three checks: Finish (any time), Gold (Author time + 10 seconds) and Author.

Traps are off until you raise Trap Percentage. `/trap slow` (or restart, kick, speed, gravity, view) tries one.

DeathLink (off by default): every so many deaths or resets (Deaths Per DeathLink) sends one, and one received restarts your level.

Commands `/levels`, `/pickup`, `/medal`, `/finish` work as a fallback.
