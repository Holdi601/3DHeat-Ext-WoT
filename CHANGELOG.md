# Changelog

## 0.8.0

- **See what broke on your tank.** When a track was shot off and when it ran again, which shell hurt a crew member
  and when he was back, and who fired it. 3DHeat shows it on the tank's card and in the Damage panel; the replay
  names the tracks, other parts only by a number. Convert older matches again to get it.

### Details

- `module` rows (`partName`, `moduleState`) for the recording player's tank, `ownParts` in the match document; replays
  of 2.x clients.
- `<match>.influences.parquet` (role `influences` in the .3dheat, row format 4 in the file's metadata), never rows of
  the main table: a crew member of your tank hurt or knocked out until he is back. The replay does not say which crew
  member, so not what it changed. `selfCheck.influences` lists what a replay does not hold.
- The side file is written also when nothing was wrong (no rows): it says the replay was read for influences, so
  3DHeat says nothing affected a shot rather than that the game's recordings hold none.
- A shot's hits with a perfect aim (`hitsBest`) are never fewer than with the aim taken: the tank's middle is not
  always its best spot, and a card read "0.96 with this aim, 0.95 with a perfect aim".

## 0.7.0

- **See your own aim.** Where the aiming circle was on the tank, where the shell went, and whether the aim, the
  spread or something in the way made it miss. Needs 3DHeat 0.3.0 to be shown; convert older matches again to get
  it.
- **See the shells that narrowly missed you.** How far they passed, on which side, over or short, and who fired
  them.
- **The winner and every destroyed tank are there.** Tanks destroyed out of sight were missing.
- **Every conversion tells you whether it is complete.** It looks for missing players, impossible positions, missing
  kills and a missing end, and says what is not right.
- **Converted matches show up in the Library by themselves.** A folder you chose yourself stays as it is, and
  matches converted before stay where they are.
- **Coming from 0.6.0 or older:** updating inside the old program does not work on Windows. Close it, click the file
  that ends in `windows-x64.zip` under **Assets** on this page, unpack it into a new folder and start it from there.
  Your settings stay. You do this only once: after that, updates install themselves. If you use the 3DHeat app, it
  updates its tools for you.

### Details

- **Near misses:** every shell that passed or landed near an enemy tank is a `nearmiss` row on that tank: how far, on which
  side, over, short, or stopped by something before it. Right to half a metre, from the replay's own shell flights.
- **Your own aim:** the replay's aiming circle is read. Each of your shots says where the circle was on the tank, where the
  shell really went and whether a miss was the aim, the spread or something in the way; the circle is on your own rows all the time.
- Shells that struck the ground or a wall have their end in the table (`impact`, `reason` `ground`).
- A battle converted before gets all this when it is converted again (`--force`).
- Every conversion checks itself: are all people of the replay there, inside the map, moving at a plausible speed,
  for the whole length, with their kills and the winner? The answer, `good` or `incomplete` with the reason, is in the
  table's footer (`heat3d_check`), in the match document (`selfCheck.check`) and on one `HEAT3D_CHECK` line per file
  (https://github.com/Holdi601/3DHeat/blob/main/docs/converters.md#the-verdict).
- `recorder` in the match document: the player whose own recording this is, by the name in the rows.
- Who won is on every row: `won`, `matchWon`, `round`, `roundEndReason`, read from the battle's result in the replay.
- Tanks destroyed out of sight keep their death and kill, at the place the result gives or the last one seen.
- An extract that writes an empty or broken .glb (or any other empty file) is no longer recorded as
  installed: the map fails with "<file>: empty or broken glTF, not installed", and the status shows such a
  file already in the levels folder as `changed`, so the program offers to extract it again.
- A check for new maps reads a game's item lists and hashes its big archives again only when the game or the tool changed,
  and no longer holds the PC up while it runs.
- Converted matches go to the 3DHeat library's own folder for the game by default, so they show up in the Library by
  themselves. Matches converted before stay where they are.

## 0.6.0

- Every match is named by what it is: `<Map>/<Map>_<Mode>_<Type>[_<Event>-<Year>][_<TeamA>-vs-<TeamB>]_[<date>-]<id>`, for example
  `04-Himmelsdorf/04-Himmelsdorf_Standard_Random_2026-11-20-123456789.parquet`. Sorted by name, the matches that belong together
  stand together, so a group is picked and loaded in one go. `_` stands only between the fields; what a file does not say is
  `unknown-mode` or `unknown-type`, never a guess; event and teams are there only when the file names them. A match
  converted before keeps its old name and is still known, so it is not converted twice; `--force` writes it again under
  the new name.

## 0.5.0

- Every row says which side of the map its team plays (`mapSide` 1 / 2, `mapSideFrom`): the same team
  assignment in Excel, Python or 3DHeat.
- Side 1 is the team that starts in the south of the map (west, where the two starts lie east and west),
  found from where each team's vehicles first appear; shells and other rows of no team get `mapSide` 0
  (`unknown`). The `team` column stays as the game numbers it. The rule is the one every 3DHeat replay
  reader uses ([map sides](https://github.com/Holdi601/3DHeat/blob/main/docs/map-side.md)).
- The match document's `selfCheck.mapSide`: the rows per side and which team has each side.

## 0.4.0

- `plugin.json`: the manifest 3DHeat's Games page reads to know what this tool does, which games it is
  for and how to call it. The release archive carries it and the tool's icon (`icon-64.png`) beside the
  program.
- The shared app (3DHeat extractor kit) with new-content detection: `status --json` reports content
  entries and the install's new items beside the maps, and `check-new [--json] [--auto-extract]` is the
  unattended check that skips the game while it runs or updates and extracts only what is new (never
  replaces files).
- Outputs made before the extract record (`.heat3d-extract.json`) existed are no longer all called
  outdated: when every output is newer than the game files it was made from it counts as current
  (`"untracked": true` in `status --json`), otherwise outdated.
- Matches converted by 0.3.0 stay current (`currentFrom` in `plugin.json`): this release does not
  change the converted output, so 3DHeat does not convert them again.

## 0.3.0

- Its own icon: the 3DHeat cube with a text badge for its game (letters in 3DHeat's colours), as the
  program, window, taskbar and docs icon.
- A new window: the 3DHeat look in dark and light (follows the system, switchable), the logo and
  icon, sharp at any display scaling. Four steps: find the game (each requirement with its fix),
  choose (maps ticked when there is something to do, filters, search; jobs with their fields
  inline), work (progress, time left, cancel), done (open in 3DHeat, open the output folder, and
  for a failure what went wrong and what to do, copy details, report a problem).
- No console window on Windows: the program is a window program. From a terminal it still prints
  as before; `heat3d-wot-cli.cmd` beside it waits for it in a terminal and passes its exit code.
- The update offer in the same look: Update now / Later / Skip this version, and "Update
  automatically" from the dialog.
- CI draws every page and dialog of the window (on Linux under a virtual display) and checks the
  Windows build is a window program.
- `heat3d-wot convert <replay>... -o <out> [--progress-json]` and `heat3d-wot info <replay> --json` (what the
  replay says about its match, read from its header without converting it), the same verbs in every
  3DHeat replay reader; the old command lines work as before.

## 0.2.0

- A standalone program for Windows, Linux (also Steam Deck) and macOS (no Python needed), built by CI with a `SHA256SUMS` file.
  Without arguments it opens a window: what is found and what is missing, and the conversions as buttons.
- `status --json` and `--check --json` for the 3DHeat app's Extractors panel; a replay reader has no maps, so
  `extract` has nothing to do.
- Updates ask first (update now / later / skip this version) unless automatic updates were chosen
  (`--auto-update`, the window's checkbox, or `HEAT3D_AUTO_UPDATE=1`).
- The install is found in Steam libraries on Windows, Linux (native, flatpak, Steam Deck) and macOS, in
  the launcher's `Games` folders, and in `~/Games` and Wine/Lutris prefixes on Linux.

## 0.1.0

- `--version` prints the command's name with the version
  (`heat3d-wot-replay 0.1.0`), as the other 3DHeat converters do.
- Documentation: a page for beginners, a key table for the match document,
  generated reference pages, no real map names or replay figures.

- Every vehicle's position, heading, pitch, roll and turret over time; every
  death and kill where it happened.
- Health changes, hits with where the shell struck, shots, tracers,
  explosions, chat, battle chat commands, camera, the results screen.
- Nothing lost: the sidecar keeps every item not read whole, and the
  self-check counts each kind.
- Installs with one pip line from the release zip, no Git needed; a pip install knows its version and updates itself with pip when a newer release is out.
- README: a quick start for new users.

## Docs

Where each feature is documented:

| Feature | Page |
|---|---|
| installing, updates | [Installing](docs/installing.md), [Before you start](docs/before-you-start.md) |
| converting, options, messages, exit status | [Converting replays](docs/converting.md), [Command reference](docs/cli-reference.md) |
| positions, heading, pitch, roll, turret | [The table](docs/table.md) |
| deaths, kills, health, hits, shots, tracers, explosions | [The table](docs/table.md) (events) |
| chat, commands, camera, periods, base capture, results | [The match document](docs/match-document.md) |
| every column and its type | [Column list](docs/columns.md) |
| the format, and how the reading was checked | [How it reads a replay](docs/how-it-reads.md) |
| sidecar, self-check | [Completeness](docs/completeness.md) |
| what it reads, licence | [Terms and licence](docs/terms.md) |
| releasing | [Maintaining](docs/maintaining.md) |
