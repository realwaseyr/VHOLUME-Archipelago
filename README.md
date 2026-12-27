# VHOLUME for Archipelago

An unofficial [Archipelago](https://archipelago.gg) multiworld randomizer for **VHOLUME**, the first-person parkour game. It includes the apworld (with Options Creator support), a VHOLUME Client and an in-game mod.

**[Download VHOLUME.apworld](https://github.com/realwaseyr/VHOLUME-Archipelago/raw/main/VHOLUME.apworld)** (version 0.17.8)

## What it does

- Levels start locked and open as their unlock items are found. Locked levels are blacked out in the level select.
- Checks are sent automatically for medal times and in-level pickups.
- 31 main levels and, optionally, as many B-Sides.
- Goal: beat every level in your seed with at least Gold, or with Author times.
- Optional traps and DeathLink.

| Level type | Checks |
| --- | --- |
| Main level | Bronze, Silver, Gold, Author (up to your chosen highest medal) and the pickup |
| B-Side | Finish (any time), Gold (Author time + 10 seconds), Author |

## Requirements

- VHOLUME on Steam (Windows)
- Archipelago 0.6.7 or newer

## Setup

1. Put `VHOLUME.apworld` in Archipelago's `custom_worlds` folder and restart the Launcher.
2. Make a YAML in Options Creator, then generate and host.
3. Close the game, open **VHOLUME Client** and type `/install`. It downloads [UE4SS 4.0.0](https://github.com/UE4SS-RE/RE-UE4SS/releases/tag/v4.0.0) (the mod loader) if you do not have it, and adds the mod. If it cannot find the game, type `/install <game folder>`.
4. Connect the client, then start the game.

## Options

| Option | Choices (default) |
| --- | --- |
| Include B-Sides | on / off (on) |
| Main Level Count | 5 to 31 (31) |
| Starting Levels | 1 to 10 (3) |
| Separate Starting Pools | on / off (off) |
| Starting B-Sides | 0 to 10 (0), used with separate pools |
| Highest Medal Check | Bronze, Silver, Gold, Author (Author) |
| Goal | All Gold, All Author (All Gold) |
| No Progression on Author Times | on / off (off) |
| Trap Percentage | 0 to 100 (0, so traps are off) |
| DeathLink | on / off (off) |
| Deaths Per DeathLink | 1 to 100 (10) |

### Traps

Each can be turned off on its own.

| Trap | Effect |
| --- | --- |
| Slow-Mo | Slow motion for 20 seconds; the run timer keeps going |
| Restart | Reloads the level |
| Kick to Menu | Sends you to the level select |
| Speed Up | Much faster acceleration and top speed for 20 seconds |
| Low Gravity | The gravity easter egg's gravity for 20 seconds |
| Field of View | The narrowest field of view for 20 seconds |

## Client commands

| Command | Use |
| --- | --- |
| `/install` | Install the mod loader and mod |
| `/levels` | List levels, lock state and medals |
| `/trap <slow, restart, kick, speed, gravity, view>` | Try a trap on yourself |
| `/pickup`, `/medal`, `/finish` | Manual fallback if something is not detected |
| `/maps` | Show which game map belongs to which level |

## Troubleshooting

- **Something is not detected:** look in `ue4ss\UE4SS.log` for lines starting `[VholumeAP]`.
- **Traps are skipped in a new seed:** delete `traps_used.json` from the `VholumeAP` folder in your user folder.

## Building from source

Zip the `VHOLUME` folder (with the folder itself at the top of the zip) and rename the file to `VHOLUME.apworld`.
