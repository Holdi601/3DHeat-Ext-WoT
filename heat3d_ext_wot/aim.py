"""
Where shells went against the tanks they were fired at: near misses of every shell whose way the replay holds, and for
the recording player's own shots the aim itself (the game's own reticle) against the shell (docs/aim.md).

What the replay gives, and how exact it is (measured on four recordings, 1.12 and 2.4.1):

- A shell's tracer: its shot number, where it left the muzzle and its velocity; and where it ended: the explosion of
  the same shot, or the start of the slow second tracer the game sends where a shell struck the ground or a wall and
  went on. The way between is the parabola of that start and velocity: carried to the recorded end it is off by 1 cm
  sideways. The fall is the shell's own (`GRAVITY` most often, up to 9 for some guns), read from each shot's two ends.
- Where the tanks are, ten times a second. The shells' clock runs behind the tanks': a shell's end lies on the struck
  tank as it was `LAG` seconds before (404 hits: 0.08 m off a tank's box on average then, 0.4 m at worst in 19 of 20;
  0.6 m on average without it, for a moving tank).
- The recording player's reticle, ten times a second: the point the gun points at and the circle's diameter there. The
  shell of the same moment passed that point by less than the circle's radius in 48 of 51 shots, in half of them by
  less than 0.26 of it.

What it does not give: other players' reticles (so no aim for them), the tanks' sizes (`TANK` is a middling tank for all)
and where a shell went that the client lost sight of (no row then).
"""

from __future__ import annotations

import math
import struct
from collections import Counter
from dataclasses import dataclass, field
from typing import Any, Callable, Iterable

import numpy as np

from . import bigworld as bw
from . import heat3d_pass as hp
from . import stream as st

#: Seconds the shells' clock runs behind the tanks' positions.
LAG = 0.35
#: The fall of a shell whose end is not known well enough to read it, metres a second squared.
GRAVITY = 6.3
#: Slower than this a tracer is what is left of a shell after it struck something, not a shot.
SHELL_MS = 300.0
#: A tank's box, metres (half length, half width, bottom, top): 95 % of 404 hits lie in it.
TANK = hp.Body(3.5, 1.7, 0.0, 2.7)
#: Near misses: "near" is 2 m from the hull's box; written up to 10 m past it, and up to 25 m for a shell that landed
#: before, behind or beside it. Shots of one player at one tank with gaps under 20 s are one situation (a duel).
LIMITS = hp.Limits(near=2.0, far=10.0, landed=25.0, burst=20.0)
NEAR_ACCURACY = 0.5
#: A position older than this does not say where a tank is.
SEEN = 1.0
#: A shell's flight is followed in pieces this long, seconds.
PIECE = 0.05
#: The tank an own shot was aimed at: the enemy the aim passed nearest, within this angle.
NEAR_DEGREES = 3.0
#: A second enemy within this many times the nearest's miss makes the target ambiguous.
AMBIGUOUS = 1.5
#: How shells spread in the circle, for a shot's chance only: a half-normal distance with this share of the radius as its
#: deviation, cut at the edge (51 own shots: half within 0.26, three in four within 0.7 of the radius).
SPREAD = 0.5

#: The table's columns this module fills.
COLUMNS = {
    "volley": "i", "aimH": "f", "aimV": "f", "shells": "i", "aimDistance": "f", "dispH": "f", "dispV": "f", "sigma": "f",
    "unitMetres": "f", "ellipseSide": "f", "ellipseAlong": "f", "targetHow": "s", "alsoNear": "s", "targetYaw": "f",
    "targetLength": "f", "targetBeam": "f", "targetHeight": "f", "aimSide": "f", "aimUp": "f", "upLift": "f", "upOff": "f",
    "leadX": "f", "leadZ": "f", "leadSide": "f", "turnSide": "f", "targetSideSpeed": "f", "hits": "i", "hitsExpected": "f",
    "hitsBest": "f", "luckJudged": "i", "endsSeen": "i", "salvoHit": "i", "seconds": "f", "fromX": "f", "fromY": "f",
    "fromZ": "f", "toX": "f", "toY": "f", "toZ": "f", "aimPointX": "f", "aimPointY": "f", "aimPointZ": "f", "aimRadius": "f",
    **hp.COLUMNS,
}  # fmt: skip


# ------------------------------------------------------------- the reticle


@dataclass
class Reticle:
    """The recording player's aiming circle over time: the point aimed at (x, y, z of the game) and its diameter there."""

    time: np.ndarray
    at: np.ndarray
    size: np.ndarray
    kind: int = -1
    #: The packets' places in the stream, for the completeness count.
    packets: tuple[int, ...] = ()

    def before(self, t: float, muzzle: np.ndarray) -> int | None:
        """
        The sample that held when a shell left at `t`: the shot itself blows the circle up at once, so of the last
        0.3 s the one with the smallest circle for its distance.
        """
        i = int(np.searchsorted(self.time, t + 1e-3, side="right"))
        best, least = None, math.inf
        for j in range(max(0, i - 4), i):
            if self.time[j] < t - 0.35:
                continue
            d = float(np.linalg.norm(self.at[j] - muzzle))
            if d > 5 and self.size[j] / d < least:
                best, least = j, self.size[j] / d
        return best


def reticle(stream: bytes, idx: np.ndarray) -> Reticle | None:
    """
    The packet that carries it, found by its shape: 60 bytes (or 52 in 1.x) of floats, all finite: the point, the
    diameter (twice in the newer one), a second point, a direction of length 1, the diameter again (not always the
    same: up to six in ten samples differ). Samples before the battle have no direction and are left out.
    """
    best: Reticle | None = None
    for size, way in ((60, 8), (52, 7)):
        for kind in np.unique(idx["type"][idx["size"] == size]):
            rows = idx[(idx["type"] == kind) & (idx["size"] == size)]
            if len(rows) < 5 or len(rows) < 0.99 * int((idx["type"] == kind).sum()):
                continue
            f = np.array([struct.unpack_from(f"<{size // 4}f", stream, int(r["at"])) for r in rows], dtype=np.float64)
            if not np.isfinite(f).all():
                continue
            unit = np.abs(np.linalg.norm(f[:, way : way + 3], axis=1) - 1) < 1e-2
            again = np.abs(f[:, 3] - f[:, way + 3]) < 1e-3
            if unit.mean() < 0.7 or again.mean() < 0.3 or (best is not None and len(best.time) >= len(rows)):
                continue
            keep = unit & (f[:, 3] > 0)
            best = Reticle(rows["time"][keep].astype(np.float64), f[keep, :3], f[keep, 3], int(kind),
                           tuple(int(a) for a in rows["at"][keep]))
    return best


# -------------------------------------------------------------- the flights


@dataclass
class Flight:
    """One shell: from the muzzle to where it ended."""

    shot: int
    shooter: int | None
    time: float
    start: np.ndarray
    velocity: np.ndarray
    fall: float = GRAVITY
    #: Where it ended and when (the shells' clock); None where the client lost it.
    end: np.ndarray | None = None
    end_time: float = math.nan
    #: Its end was an explosion the game sent (else the start of what was left of it).
    exploded: bool = False
    #: Whom it struck.
    hit: set[int] = field(default_factory=set)

    @property
    def level(self) -> float:
        return math.hypot(self.velocity[0], self.velocity[2])

    def at(self, s: float) -> np.ndarray:
        return self.start + self.velocity * s - np.array([0.0, self.fall * s * s / 2, 0.0])

    def way(self) -> list[tuple[float, float, float, float]]:
        """Straight pieces to its end, in metres east, north, up."""
        t = self.end_time - self.time
        n = max(1, math.ceil(t / PIECE))
        out = [(self.time + t * i / n, *_up(self.at(t * i / n))) for i in range(n)]
        return out + [(self.end_time, *_up(self.end))]


def _up(p: Iterable[float]) -> tuple[float, float, float]:
    """The game's x, y up, z north as east, north, up - and back (it is its own inverse)."""
    x, y, z = p
    return float(x), float(z), float(y)


def flights(dec: st.Decoded) -> list[Flight]:
    """Every shell whose tracer the replay holds, with its end where it holds that."""
    explosions = {i.shot: i for i in dec.impacts}
    of: dict[int, list[st.Tracer]] = {}
    for tr in dec.tracers:
        of.setdefault(tr.shot, []).append(tr)
    struck: dict[int, list[st.Hit]] = {}
    for h in dec.hits:
        struck.setdefault(h.attacker, []).append(h)
    out: list[Flight] = []
    for shot, trs in of.items():
        trs = sorted(trs, key=lambda t: (t.time, -float(np.linalg.norm(t.velocity))))
        first = trs[0]
        if float(np.linalg.norm(first.velocity)) < SHELL_MS:
            continue  # what was left of a shell whose flight the client did not see
        f = Flight(shot, first.shooter, first.time, np.array(first.start, float), np.array(first.velocity, float))
        if shot in explosions and len(trs) == 1:
            f.end, f.exploded = np.array(explosions[shot].point, float), True
        elif len(trs) > 1:
            # Struck something and went on: the first stretch ends where the second starts.
            f.end = np.array(trs[1].start, float)
        if f.end is not None:
            d = f.end - f.start
            t = math.hypot(d[0], d[2]) / f.level if f.level > 1 else 0.0
            if not 0 < t < 20:
                f.end = None
            else:
                f.end_time = f.time + t
                fall = -2 * (d[1] - f.velocity[1] * t) / (t * t)
                if t > 0.15 and 4 < fall < 12:
                    f.fall = fall
                heard = explosions[shot].time if f.exploded else trs[1].time
                f.hit = {h.victim for h in struck.get(f.shooter or -1, []) if abs(h.time - heard) <= 0.25
                         or abs(h.time - f.end_time) <= 0.15}
        out.append(f)
    return sorted(out, key=lambda f: f.time)


# --------------------------------------------------------------- the tanks


def poses(track: bw.Track, until: float) -> Callable[[float], "hp.Pose | None"]:
    """Where a tank was at a time of the shells' clock, east, north, up; None unseen or dead."""

    def at(t: float) -> hp.Pose | None:
        t -= LAG
        if t > until:
            return None
        j = int(np.searchsorted(track.time, t, side="right"))
        if j == 0 or t - track.time[j - 1] > SEEN:
            return None
        i, s = j - 1, 0.0
        if j < len(track.time) and track.time[j] - track.time[i] <= SEEN:
            s = float((t - track.time[i]) / max(track.time[j] - track.time[i], 1e-6))
        else:
            j = i
        x, y, z = (float(a[i] + (a[j] - a[i]) * s) for a in (track.x, track.y, track.z))
        return hp.Pose(x, z, y, math.degrees(track.yaw[i]), -math.degrees(track.pitch[i]), -math.degrees(track.roll[i]))

    return at


# ----------------------------------------------------------------- the rows


@dataclass
class Result:
    #: Rows: event, the table's time, the player's vehicle id, place, and the columns.
    rows: list[tuple[str, float, int, tuple[float, float, float], dict[str, Any]]] = field(default_factory=list)
    #: By shot number: columns for its `shot` row and its `impact` row.
    shots: dict[int, dict[str, Any]] = field(default_factory=dict)
    impacts: dict[int, dict[str, Any]] = field(default_factory=dict)
    #: Ends of shells that struck the ground or a wall, which the game sends no explosion for.
    grounds: list[Flight] = field(default_factory=list)
    check: dict[str, Any] = field(default_factory=dict)


def judge(dec: st.Decoded, tracks: dict[int, bw.Track], team: dict[int, str], deaths: dict[int, float],
          own: int | None, ret: Reticle | None, label: Callable[[int | None], "str | None"]) -> Result:
    """All rows of a battle: see the module's note. `team`: each vehicle's; `deaths`: when each died."""
    out = Result()
    fl = flights(dec)
    at = {v: poses(t, deaths.get(v, math.inf)) for v, t in tracks.items() if len(t.time)}
    passer = hp.Passer(LIMITS)
    count: Counter = Counter()
    made: list[tuple[Flight, hp.Found]] = []
    volley = 0
    judged: list[dict[str, Any]] = []
    for f in fl:
        count["shells"] += 1
        if f.end is None:
            count["endUnknown"] += 1
        else:
            out.impacts[f.shot] = {"reason": "hit" if f.hit else "ground",
                                   "other": label(next(iter(sorted(f.hit)), None)) if f.hit else None}
            if not f.exploded:
                out.grounds.append(f)
        enemies = [v for v in at if f.shooter in team and v != f.shooter and team.get(v) not in ("", None, team[f.shooter])]
        aimed = None
        if own is not None and f.shooter == own and ret is not None:
            row = _own(f, enemies, at, ret, label)
            if row is not None:
                volley += 1
                aimed = row.pop("target")
                q = (row.pop("x"), row.pop("y"), row.pop("z"))
                h, v = row.pop("aimH"), row.pop("aimV")
                row["volley"] = volley
                out.shots[f.shot] = {"volley": volley, "aimH": h, "aimV": v}
                if f.shot in out.impacts:
                    out.impacts[f.shot].update(volley=volley, salvoHit=int(aimed is not None and aimed in f.hit))
                out.rows.append(("salvo", f.time, own, q, row))
                judged.append({**row, "aimH": h, "aimV": v})
        if f.shooter is None or f.shooter not in team:
            count["shooterUnknown"] += 1
            continue
        if f.end is None:
            continue
        found = passer.shot(f.shooter, f.way(), [(v, TANK, at[v]) for v in enemies], True, hit=f.hit,
                            target=aimed if aimed is not None and aimed not in f.hit else None)
        if found and all(x.role != "target" for x in found) and not f.hit:
            min(found, key=lambda x: x.miss.distance).role = "target"  # it came by others, not by the one aimed at
        made += [(f, x) for x in found]
    passer.bursts()
    for f, x in made:
        # The way, its end and the tanks are recorded; what a wall kept from flying on is worked out.
        cols = hp.columns(x, x.miss.kind == "cover", _up(f.end), _up)
        out.rows.append(("nearmiss", x.time, x.key, _up(x.pose[:3]),
                         {"other": label(f.shooter), **dict(zip(("fromX", "fromY", "fromZ"), map(float, f.start))), **cols}))
    out.check = _check(count, passer, made, judged, ret)
    return out


def _check(count: Counter, passer: hp.Passer, made: list, judged: list[dict], ret: Reticle | None) -> dict[str, Any]:
    known = [r for r in judged if r.get("hits") is not None]
    return {
        "shells": count["shells"], "endUnknown": count["endUnknown"], "shooterUnknown": count["shooterUnknown"],
        "nearMisses": len(made), "nearKinds": dict(sorted(passer.counts.items())), "nearAccuracy": NEAR_ACCURACY,
        "near": LIMITS.near, "nearLimit": LIMITS.far, "landedLimit": LIMITS.landed, "clockLag": LAG,
        "reticle": len(ret.time) if ret is not None else 0,
        "own": {"shots": len(judged), "judged": len(known), "hits": sum(r["hits"] for r in known),
                "expected": round(sum(r["hitsExpected"] for r in known), 1),
                "inCircle": sum(math.hypot(r["aimH"], r["aimV"]) <= 1 for r in judged),
                "reasons": dict(Counter(r["reason"] or "hit" for r in known))},
    }


# ------------------------------------------------- the recording player's aim


def _own(f: Flight, enemies: list[int], at: dict[int, Callable], ret: Reticle, label: Callable) -> dict[str, Any] | None:
    """The `salvo` row of an own shot: the reticle's point and circle against the tank aimed at and the shell's own way."""
    i = ret.before(f.time, f.start)
    if i is None:
        return None
    level = f.level
    fwd = (f.velocity[0] / level, f.velocity[2] / level)
    right = (fwd[1], -fwd[0])
    q = ret.at[i]
    d = q - f.start
    dist = d[0] * fwd[0] + d[2] * fwd[1]
    if dist < 5:
        return None
    # How far the shell's way passed from the point aimed at, as an angle: the aim's way is the shell's turned by it.
    off = f.at(dist / level) - q
    aside, aup = (off[0] * right[0] + off[2] * right[1]) / dist, off[1] / dist
    radius = float(ret.size[i]) / 2 / dist

    def shell(s: float, h: float = 0.0, v: float = 0.0) -> np.ndarray:
        """The shell's way `s` metres out, turned by angles `h` to the right and `v` up."""
        p = f.at(s / level)
        return p + np.array([right[0] * h * s, v * s, right[1] * h * s])

    def meets(p: hp.Pose, h: float, v: float) -> tuple[float, float]:
        """The gap a way so turned leaves to a tank there, and how far out."""
        s = max((p.x - f.start[0]) * fwd[0] + (p.y - f.start[2]) * fwd[1], 1.0)
        fr = hp.frame_of(p.head, p.pitch, p.roll)
        a, b = shell(max(s - 6, 0.0), h, v), shell(s + 6, h, v)
        rel = lambda w: hp.in_frame(fr, w[0] - p.x, w[2] - p.y, w[1] - p.z)  # noqa: E731
        return hp.nearest(TANK, rel(a), rel(b))[1], s

    found: list[tuple[float, float, int, hp.Pose, float]] = []
    for v in enemies:
        now = at[v](f.time)
        if now is None:
            continue
        s = (now.x - f.start[0]) * fwd[0] + (now.y - f.start[2]) * fwd[1]
        p = at[v](f.time + max(s, 0) / level)
        if s < 3 or p is None:
            continue
        gap, s = meets(p, -aside, -aup)
        found.append((math.degrees(math.atan2(gap, s)), gap, v, p, s))
    found.sort(key=lambda x: (x[2] not in f.hit, x[0]))
    row: dict[str, Any] = {
        "shells": 1, "unitMetres": 1.0, "ellipseSide": 0.0, "ellipseAlong": 0.0, "sigma": 1 / SPREAD, "luckJudged": 0,
        "upLift": 0.0, "upOff": (TANK.top - TANK.bottom) / 2, "dirX": fwd[0], "dirY": 0.0, "dirZ": fwd[1],
        **dict(zip(("fromX", "fromY", "fromZ"), map(float, f.start))), "aimPointX": float(q[0]), "aimPointY": float(q[1]),
        "aimPointZ": float(q[2]), "aimRadius": float(ret.size[i]) / 2, "aimH": aside / radius if radius > 0 else 0.0,
        "aimV": aup / radius if radius > 0 else 0.0, "endsSeen": int(f.end is not None),
    }  # fmt: skip
    if not found or (found[0][2] not in f.hit and found[0][0] > NEAR_DEGREES):
        return {**row, "target": None, "x": float(q[0]), "y": float(q[1]), "z": float(q[2]), "aimDistance": float(dist),
                "dispH": radius * dist, "dispV": radius * dist, "targetHow": "none", "hits": None, "reason": ""}
    angle, aim_gap, v, p, s = found[0]
    how = "hit" if v in f.hit else "nearest"
    also = next((x for x in found[1:] if x[0] <= max(angle * AMBIGUOUS, 0.2)), None)
    centre = np.array([p.x, p.z + TANK.mid, p.y])
    a = shell(s, -aside, -aup)
    side = (a[0] - centre[0]) * right[0] + (a[2] - centre[2]) * right[1]
    # Where its speed when the shell left would have taken it.
    now, was = at[v](f.time), at[v](f.time - 0.5)
    lead, speed = None, 0.0
    if now is not None and was is not None:
        t = s / level
        vx, vy = (now.x - was.x) / 0.5, (now.y - was.y) / 0.5
        lead = (now.x + vx * t, now.y + vy * t)
        speed = vx * right[0] + vy * right[1]
    lead_side = (a[0] - lead[0]) * right[0] + (a[2] - lead[1]) * right[1] if lead else side
    shell_gap = meets(p, 0.0, 0.0)[0]
    chance, best = _chance(lambda h, u: meets(p, h, u)[0] <= 0, -aside, -aup, radius,
                           -((f.at(s / level) - centre)[0] * right[0] + (f.at(s / level) - centre)[2] * right[1]) / s,
                           -(f.at(s / level) - centre)[1] / s)
    # A shell the client lost sight of says nothing of whether it hit.
    hit = int(v in f.hit) if f.end is not None else None
    stopped = f.end is not None and (f.end[0] - f.start[0]) * fwd[0] + (f.end[2] - f.start[2]) * fwd[1] < s - math.hypot(TANK.hl, TANK.hw)
    if hit is None:
        reason = ""
    elif hit:
        reason = "lucky" if aim_gap > 0 else ""
    elif stopped and (shell_gap <= 0 or aim_gap <= 0):
        reason = "ground"  # it struck something before the tank
    else:
        reason = "luck" if aim_gap <= 0 else "aim"
    return {**row, "target": v, "other": label(v), "x": float(a[0]), "y": float(a[1]), "z": float(a[2]), "aimDistance": float(s),
            "dispH": radius * s, "dispV": radius * s, "targetHow": how + ("+ambiguous" if also else ""), "alsoNear": label(also[2]) if also else None,
            "toX": float(centre[0]), "toY": float(centre[1]), "toZ": float(centre[2]), "targetYaw": math.radians(p.head),
            "targetLength": TANK.hl * 2, "targetBeam": TANK.hw * 2, "targetHeight": TANK.top - TANK.bottom, "aimSide": float(side),
            "aimUp": float(a[1] - centre[1]), "leadX": lead[0] if lead else None, "leadZ": lead[1] if lead else None,
            "leadSide": float(lead_side), "turnSide": float(side - lead_side), "targetSideSpeed": speed, "hits": hit,
            "hitsExpected": chance, "hitsBest": best, "seconds": float(s / level), "reason": reason}  # fmt: skip


_R = [(k + 0.5) / 10 for k in range(10)]


def _chance(on: Callable[[float, float], bool], h: float, v: float, radius: float, bh: float, bv: float) -> tuple[float, float]:
    """
    The share of the circle's shells that meet the tank, aimed as it was and at its middle (see `SPREAD`). The middle
    is not always the tank's best spot (its shape, the sampled circle): a perfect aim never gets fewer than the aim
    taken.
    """
    top = math.erf(1 / (SPREAD * math.sqrt(2)))
    spots = []
    for k in _R:
        # The distance under which a share `k` lands, found by halving.
        lo, hi = 0.0, 1.0
        for _ in range(30):
            m = (lo + hi) / 2
            lo, hi = (m, hi) if math.erf(m / (SPREAD * math.sqrt(2))) / top < k else (lo, m)
        spots += [(lo * math.cos(j * math.pi / 6), lo * math.sin(j * math.pi / 6)) for j in range(12)]
    n = len(spots)
    aimed, middle = (sum(on(a + x * radius, b + y * radius) for x, y in spots) / n for a, b in ((h, v), (bh, bv)))
    return aimed, max(middle, aimed)
