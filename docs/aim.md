---
title: Aim and near misses
nav_order: 8
---

# Aim and near misses

Where shells went against the tanks they were fired at: who was narrowly missed, by how far and on which side, and, for
your own shots, whether a miss was your aim or the spread. 3DHeat shows both: [Near misses](https://holdi601.github.io/3DHeat/near-misses.html)
and [Aim and shells](https://holdi601.github.io/3DHeat/aim-and-shells.html).

## What a replay holds

- **Every shell the client saw**: a number, where it left the muzzle, its velocity, and where it ended (its explosion, or
  the place where it struck the ground or a wall and its rest flew on). The way between is worked out from the start: at
  the recorded end it is off by a centimetre sideways. How fast a shell falls differs by gun and is read from each shot.
- **Where the tanks are**, ten times a second: your own team always, enemies while spotted.
- **Your own reticle**, ten times a second: the point your gun pointed at and the size of the circle there.

It does not hold other players' reticles, the tanks' sizes, or where a shell went that your client lost sight of.

## Near misses

One `nearmiss` row for each enemy tank a shell passed, on the row of the tank it missed (`other` fired):

| Column | What |
|---|---|
| `missKind` | `beside`, `over`, `under`, `short` (it struck the ground before the tank), `cover` (something before the tank stopped it) |
| `missRole` | `target` the tank it was meant for, or came nearest to; `bystander` another it passed |
| `missDistance` | metres from the tank's box; `short`: on the ground from its edge to the impact; `cover`: the gap the way would have had (0: it would have hit) |
| `missRight`, `missUp`, `missFwd` | where it passed, metres from the tank's middle, in the tank's own frame |
| `missPassUp` | `short` only: how far over (+) or under (-) the middle the way would have passed |
| `closeX/Y/Z`, `impactX/Y/Z`, `fromX/Y/Z` | the way's nearest point, where the shell ended, where it left the gun |
| `missCalc` | 1 for `cover` (worked out), else 0 |
| `burst` | one shooter's shots at one tank, gaps under 20 s, are one situation |
| `missNear` | the distance as a share of 2 m, at most 1 |

"Near" is 2 m from the hull. Rows are written up to 10 m past it, and up to 25 m for a shell that landed. There is no row
for a tank the shell struck, for your own side, for a shell that passed through a tank's box without a hit being known, or
for a tank not seen at that moment.

**Walls:** a shell that struck one ended there, and the replay says where, so the way to every near miss was free. A shell
whose end the replay does not hold gives no near miss (`endUnknown` counts them).

**How exact:** 0.5 m. On four recordings (404 hits), the recorded end of a shell lay within 0.4 m of the struck tank's box in
19 of 20 hits, once the tank was taken as it was 0.35 s earlier: the replay's shells run that much behind its tanks. All
tanks share one box, 7 m long, 3.4 m wide and 2.7 m high, as the replay does not say how big a tank is.

Shells that struck the ground or a wall are `impact` rows too now (`reason` `ground`; `hit` for those that struck a tank,
`other` the tank).

## Your own aim

Every shot of the recording player has a `salvo` row: the circle in the moment before the shot (the shot itself blows it
up), against the tank you hit or, for a miss, the enemy your aim passed nearest (within 3 degrees):

| Column | What |
|---|---|
| `aimPointX/Y/Z`, `aimRadius` | the point your gun pointed at and the circle's radius there (also on your own `position` rows, all the time) |
| `aimSide`, `aimUp` | where your aim passed the tank's middle: metres to the right, metres up |
| `dispH`, `dispV` | the circle's radius at the tank |
| `aimH`, `aimV` (on the `shot` row) | the shell's place in the circle, in radii |
| `reason` | for a miss: `aim` (your aim was off the tank), `luck` (it was on the tank, the spread took the shell off it), `ground` (the shell struck something before the tank); for a hit, `lucky` where only the spread brought it there |
| `hitsExpected`, `hitsBest` | the chance of a hit with this aim, and aimed at the tank's middle |
| `leadX/Z`, `leadSide`, `turnSide` | where the tank's speed would have taken it, and your aim against that |

**How exact:** on 51 own shots, 48 shells passed inside the circle, half of them within 0.26 of its radius. The chance uses a
simple spread fitted to those few shots, and no armour: a `hit` is a shell that struck, whether it went through or not.
Expected and real hits over the 47 judged shots: 45 and 41.

The match document counts it all in `selfCheck.aim`.

---

Part of [3DHeat](https://github.com/Holdi601/3DHeat) ([documentation](https://holdi601.github.io/3DHeat/)). Source: [3DHeat-Ext-WoT](https://github.com/Holdi601/3DHeat-Ext-WoT).
