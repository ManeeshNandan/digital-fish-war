# DIGITAL FISH WAR — LAN Edition

A colourful ASCII multiplayer arcade game. One computer hosts the server; two to eight players join from their own browsers on the same LAN. No PostgreSQL, Redis, cloud account, CDN or internet connection is needed during gameplay.

# Digital Fish War

![Digital Fish War](screenshots/banner.png)

**Eat. Evolve. Fight. Conquer.**

An open-source ASCII LAN multiplayer combat game.

## Game Artwork

### Underwater Combat

![Combat Concept](screenshots/combat-concept.png)

### LAN Multiplayer

![Multiplayer Concept](screenshots/multiplayer-concept.png)

*Promotional concept artwork.*

## Quick start (Windows)

1. Install Python 3.10+ on the host computer (enable Add Python to PATH).
2. Extract this ZIP and open Command Prompt in the DigitalFishWar folder.
3. Run `python -m pip install -r requirements.txt` (internet needed for initial dependency installation unless using cached wheels).
4. Run `python main.py` or double-click `start.bat`.
5. Host opens http://localhost:8000 and creates a room.
6. Run `ipconfig` on host and find the active Wi-Fi/Ethernet IPv4 address. Other players open `http://HOST_IP:8000`, e.g. http://192.168.1.101:8000. Select the room or enter its code. Guests press Ready; host starts.

## macOS / Linux

Run `python3 -m venv .venv`, `source .venv/bin/activate`, `python -m pip install -r requirements.txt`, then `python main.py`. Find the host's LAN IP in network settings (`hostname -I` on Linux, `ipconfig getifaddr en0` on many Macs).

## Network troubleshooting

Allow incoming TCP 8000 on the host's private network firewall. On Windows, allow Python on Private networks if prompted. Do not disable the firewall. Both devices must be able to reach one another; guest Wi-Fi/client isolation or corporate VLAN policies may prevent this. On Windows test from another device using PowerShell: `Test-NetConnection HOST_IP -Port 8000`. No router port forwarding is needed. This is a trusted-LAN application, not a hardened public internet service. Keep a single server process; do not use multiple Uvicorn workers because room state is in memory.

## Controls

WASD or arrow keys: move. Space: bite. Shift: dash (level 2). Q: tail whip (level 3). E: bubble cannon (level 4). R: rage area attack (level 5). Hold a key to repeat when cooldown/stamina permit. Touch controls appear on small screens or touch devices. Sound is optional and starts muted. Food is collected on contact.

## Gameplay

- Evolution levels: 0 / 100 / 300 / 600 / 1000 XP. Max HP: 100 / 130 / 170 / 220 / 300. Attack: 10 / 16 / 25 / 35 / 50. Defence: 0 / 5 / 10 / 20 / 30 percent. Max-HP increases also add the difference to current HP.
- Plankton (.) +5 XP/+5 score; shrimp (*) +15 XP/+10 score/+15 stamina; small fish (><>) +30 XP/+25 score; healing algae (+) +5 XP/+5 score/+25 HP; energy coral (&) +10 XP/+10 score/+50 stamina; treasure ($) +100 score, no XP; golden fish (@) +100 XP/+75 score; poison (x) -20 HP; shield [B] blocks three hits; speed [S] boosts movement for eight seconds.
- Food restores hunger except treasure, poison and power-ups. Hunger drains over time; low hunger reduces attack and speed, zero hunger damages health. Stamina regenerates. Attack damage is reduced by defence. A successful damaging hit earns 15 points; knockout earns 250 points and 150 XP. A level advantage of two and enemy health at or below 20% enables a lethal bite (unless protected). Respawn modes retain 70% XP after death and grant temporary protection.
- Duel: exactly two players, knockout or highest score at timeout. Survival: last living fish or highest score at timeout. Food Frenzy: first to 1000 points or highest score at timeout. Free for All: highest score. Deathmatch: most kills, then score. Team Battle: alternating colour slots, no friendly fire, highest combined score; even player count required. Ties draw when primary and secondary ranking values are equal.
- Five arenas, three random events (Food Rain, Treasure Rush, Toxic Tide), animated ASCII visuals, power-ups, leaderboard and match results. Host can return everyone to lobby for a rematch.
- Brief connection loss during active matches is retried for up to 30 seconds; disconnected fish are inactive. Host role transfers if host disconnects. Reconnection is best-effort; refreshing the browser loses the session token. Shutting down the server ends all active matches.

## Storage and testing

`finwars.db` is created automatically. SQLite stores completed match results; live game data is held in RAM. Delete the database only if you want to clear history. No persistent user accounts or cosmetic unlocks are included.

`python -m unittest -v test_game` runs engine tests. `python integration_test.py` checks two independent WebSocket clients against a running server on port 8000. JavaScript syntax was checked with Node. Physical two-device LAN testing, browser visual testing and eight-player load testing have not been performed. AI creatures/bots, boss battles, permanent player progression, automatic network-wide server discovery and packaged native executables are not included in this release. The room list discovers rooms on the server you open, not other hosts on the LAN.

## V1.1 compact combat update
All abilities are available from level 1. Hold WASD/arrow keys to swim; Shift boosts speed 2.6x for 0.85 seconds (2.5s cooldown, 12 stamina); F or hold left mouse button on the arena fires in the last swimming direction (4 stamina, 0.24s cooldown). Space bites, Q tail whips, E fires a bubble, R performs rage. Evolution still increases attack damage and health. Short key taps are sent immediately and queued on the server for the next tick. The HUD shows cooldown and low energy. Replace the old source files, restart the host, and refresh all browsers. Preserve finwars.db to keep match history.
