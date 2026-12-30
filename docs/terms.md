---
title: Terms and licence
nav_order: 10
---

# Terms and licence

## What it reads

The converter reads replay files that the game wrote on your own computer,
after the battle and outside the game. It changes nothing in the game, talks
to no server and shows nothing during a battle. Nothing from the game is
shipped or redistributed with it: no game assets, no game code, no DLLs. What
it writes stays on your computer.

3DHeat is not affiliated with or endorsed by Wargaming. World of Tanks and
related names and trademarks belong to their owners.

Rights holders: open an issue at
<https://github.com/Holdi601/3DHeat-Ext-WoT/issues> - we respond quickly and
remove anything on request.

## Licence and sources

MIT ([`LICENSE`](https://github.com/Holdi601/3DHeat-Ext-WoT/blob/main/LICENSE)). Needs numpy (BSD-3-Clause) and pyarrow
(Apache-2.0). Written for this project: the Blowfish cipher here is its own,
with its tables computed from the digits of pi as the cipher defines them.
Facts about the format (the container, the cipher, the position packet) are
common knowledge among replay tools - evido/wotreplay-parser (BSD-3-Clause)
documents them; no code was taken from it or from any other project.

`bigworld.py` and `table.py` are the same files as in the World of Warships
converter ([3DHeat-Ext-WoWs](https://github.com/Holdi601/3DHeat-Ext-WoWs)); change both together.

---

Part of [3DHeat](https://github.com/Holdi601/3DHeat) ([documentation](https://holdi601.github.io/3DHeat/)). Source: [3DHeat-Ext-WoT](https://github.com/Holdi601/3DHeat-Ext-WoT).
