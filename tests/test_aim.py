"""
Near misses and the recording player's aim, on a replay built here: I stand still and fire north-east at a tank 200 m
off; the method numbers are made up.
"""

from __future__ import annotations

import math
import struct

import numpy as np
import pytest

from heat3d_ext_wot import aim
from heat3d_ext_wot import bigworld as bw
from heat3d_ext_wot.replay import HINTS, KEY, read
from test_stream import HITS, IMPACT, SHOT, TRACER, call
from test_wot import ALLY, AVATAR, ENEMY, HEADER, ME, position, results

V, G = 900.0, 6.3
MUZZLE = (0.0, 2.0, 0.0)
RETICLE = 26
#: The tank aimed at stands 200 m north, broadside on (heading east).
TANK = (0.0, 0.0, 200.0)


def aimed(x: float, y: float, z: float) -> tuple[float, float, float]:
    """The velocity that meets a point, against the fall."""
    d = math.hypot(x, z)
    t = d / V
    return x / t, (y - MUZZLE[1]) / t + G * t / 2, z / t


def tracer(t: float, shooter: int, shot: int, start, vel) -> bytes:
    return call(8, t, AVATAR, TRACER, struct.pack("<II4sf3f3f", shooter, shot, bytes(4), 105.0, *start, *vel) + bytes(14))


def circle(t: float, point, diameter: float) -> bytes:
    f = (*point, diameter, diameter, *point, 0.0, 0.0, 1.0, diameter, -1.0, -1.0, -1.0)
    return bw.packet(RETICLE, t, struct.pack("<15f", *f))


#: My shots: when, the point the circle's middle is on, the point the shell flies to, where it ends on that line (its
#: distance north, None: on the point itself), and how it ends.
SHOTS = [
    (6.0, (0.0, 1.35, 200.0), (0.3, 1.0, 200.0), 198.3, "hit"),
    (8.0, (0.0, 1.35, 200.0), (4.9, 1.35, 200.0), 260.0, "ground"),  # the spread took it 1.4 m past the tank's end
    (10.0, (0.0, -0.4, 180.0), (0.0, 0.0, 186.0), None, "ground"),  # into the ground before it
    (12.0, (-9.0, 1.35, 200.0), (-9.0, 1.35, 200.0), 230.0, "ground"),  # aimed past it
    (14.0, (0.0, 1.35, 200.0), (0.5, 1.35, 200.0), 180.0, "ground"),  # into a wall before it
]


def stream() -> bytes:
    out = bytearray()
    for i in range(201):
        t = round(i / 10, 2)
        out += bw.packet(10, t, position(ME, 0.0, 0.1, 0.0, 0.0))
        out += bw.packet(10, t, position(ALLY, 2.0, 0.0, 150.0, 0.0))  # my own side stands in the way: never missed
        out += bw.packet(10, t, position(ENEMY, *TANK, math.pi / 2))
        at = next((s for s in SHOTS if s[0] - 1.95 < t <= s[0] + 0.05), SHOTS[0])
        d = math.hypot(at[1][0], at[1][2])
        # Fully aimed 4 m across at the tank; the shot itself blows it up at once.
        out += circle(t, at[1], 0.02 * d if abs(t - at[0]) > 0.05 else 0.06 * d)
        for n, s in enumerate(SHOTS):
            if s[0] != t:
                continue
            vel = aimed(*s[2])
            T = (s[3] / vel[2]) if s[3] is not None else s[2][2] / vel[2]
            end = (vel[0] * T, MUZZLE[1] + vel[1] * T - G * T * T / 2, vel[2] * T)
            out += call(8, t, ME, SHOT, bytes([1, 0, 0]))
            out += tracer(t, ME, 9000 + n, MUZZLE, vel)
            if s[4] == "hit":
                out += call(8, t + 0.2, AVATAR, IMPACT, struct.pack("<I3f", 9000 + n, *end))
                out += call(8, t + 0.2, ENEMY, HITS, struct.pack("<IB", ME, 1) + bytes(16) + bytes([0x22, 3])
                            + struct.pack("<I", 0) + bytes(7))
            else:
                # What is left of it flies on, slowly, from where it struck.
                out += tracer(t + 0.2, ME, 9000 + n, end, (20.0, 15.0, 5.0))
        # The tank fires back until the shapes are certain; those end on my hull.
        if i in (30, 34, 38, 42, 46):
            vel = (0.0, 1.0, -V)
            T = 198 / V
            out += call(8, t, ENEMY, SHOT, bytes([1, 0, 0]))
            out += tracer(t, ENEMY, 8900 + i, (0.0, 2.0, 200.0), vel)
            out += call(8, t + 0.2, AVATAR, IMPACT, struct.pack("<I3f", 8900 + i, 0.0, 2.0 + T - G * T * T / 2, 2.0))
            out += call(8, t + 0.2, ME, HITS, struct.pack("<IB", ENEMY, 1) + bytes(16) + bytes([0x22, 3]) + struct.pack("<I", 0) + bytes(7))
    return bytes(out)


@pytest.fixture(scope="module")
def match():
    return read(bw.encipher([HEADER, results(enemy_life=18)], stream(), KEY))


def rows(m, event):
    return [{c: v[i] for c, v in m.rows.items() if v[i] is not None} for i, e in enumerate(m.rows["event"]) if e == event]


def test_every_shell_is_judged_against_the_tank_it_passed(match):
    miss = [r for r in rows(match, "nearmiss") if r["other"] == "me"]
    # The enemy's shells passed my ally on their way to me: a bystander.
    assert {(r["player"], r["missRole"]) for r in rows(match, "nearmiss") if r["other"] == "foe"} == {("friend", "bystander")}
    assert [(r["player"], r["other"], r["missKind"], r["missRole"]) for r in miss] == [
        ("foe", "me", "beside", "target"), ("foe", "me", "short", "target"), ("foe", "me", "beside", "target"),
        ("foe", "me", "cover", "target")]
    past, short, aside, wall = miss
    # Broadside on, heading east: its front end is 3.5 m east of its middle.
    assert past["missDistance"] == pytest.approx(1.36, abs=0.05) and past["missFwd"] == pytest.approx(4.86, abs=0.05)
    assert past["missUp"] == pytest.approx(0, abs=0.05) and past["missCalc"] == 0
    assert (past["closeX"], past["closeZ"]) == pytest.approx((4.9, 200), abs=1.8)
    assert past["impactZ"] == pytest.approx(260, abs=0.1) and past["fromY"] == 2.0 and past["team"] == "2"
    assert short["missDistance"] == pytest.approx(14 - 1.7, abs=0.05) and short["missPassUp"] < -1
    assert (short["closeZ"], short["impactZ"]) == pytest.approx((186, 186), abs=0.1)
    assert aside["missDistance"] == pytest.approx(5.42, abs=0.05) and aside["missFwd"] < -8
    assert wall["missDistance"] == pytest.approx(0, abs=1e-3) and wall["missCalc"] == 1 and "closeX" not in wall
    # Shots two seconds apart at one tank are one situation.
    assert len({r["burst"] for r in miss}) == 1


def test_my_own_circle_tells_the_aim_from_the_spread(match):
    s = rows(match, "salvo")
    assert [(r["reason"], r["hits"], r["other"], r["targetHow"]) for r in s] == [
        ("", 1, "foe", "hit"), ("luck", 0, "foe", "nearest"), ("aim", 0, "foe", "nearest"), ("aim", 0, "foe", "nearest"),
        ("ground", 0, "foe", "nearest")]
    first, luck, low, aside, _ = s
    # The circle before the shot blew it up: 4 m across at 200 m.
    assert all(r["dispH"] == pytest.approx(2.0, abs=0.05) for r in s) and first["aimDistance"] == pytest.approx(200, abs=0.1)
    assert (first["aimSide"], first["aimUp"]) == pytest.approx((0, 0), abs=0.05)
    assert first["hitsExpected"] > 0.9 and aside["hitsExpected"] == 0 and aside["hitsBest"] > 0.9
    # a perfect aim never gets fewer hits than the aim taken
    assert all(r["hitsBest"] >= r["hitsExpected"] for r in s)
    assert aside["aimSide"] == pytest.approx(-9, abs=0.05) and low["aimUp"] < -1.5
    assert (luck["aimPointX"], luck["aimPointZ"]) == pytest.approx((0, 200)) and luck["aimRadius"] == pytest.approx(2)
    shot = {r["volley"]: r for r in rows(match, "shot") if "volley" in r}
    assert shot[2]["aimH"] == pytest.approx(4.9 / 2, abs=0.05) and shot[2]["aimV"] == pytest.approx(0, abs=0.05)
    assert shot[1]["aimH"] == pytest.approx(0.15, abs=0.03)
    ends = {r["volley"]: (r["reason"], r["salvoHit"]) for r in rows(match, "impact") if "volley" in r}
    assert ends == {1: ("hit", 1), 2: ("ground", 0), 3: ("ground", 0), 4: ("ground", 0), 5: ("ground", 0)}
    # Only the recording player's circle is in a replay.
    assert {r["player"] for r in s} == {"me"}


def test_the_circle_is_on_my_own_rows_and_the_check_counts(match):
    own = [r for r in rows(match, "position") if r["own"] == 1 and r["time"] == pytest.approx(12.0)]
    assert own[0]["aimPointX"] == pytest.approx(-9) and own[0]["aimRadius"] > 0
    assert all("aimRadius" not in r for r in rows(match, "position") if r["own"] == 0)
    c = match.summary["selfCheck"]["aim"]
    assert (c["shells"], c["endUnknown"], c["nearMisses"], c["nearAccuracy"]) == (10, 0, 9, 0.5)
    assert c["own"]["judged"] == 5 and c["own"]["hits"] == 1 and c["own"]["reasons"] == {"hit": 1, "luck": 1, "aim": 2, "ground": 1}
    done = match.summary["selfCheck"]["completeness"]["types"][f"packet {RETICLE}"]
    assert done["partial"] == done["seen"] == 201
    assert {"missDistance", "aimUp", "volley"} <= set(HINTS["columns"]["extra"])


def test_a_shell_is_followed_by_its_own_fall_and_the_tanks_clock():
    f = aim.Flight(1, 1, 10.0, np.array([0.0, 2, 0]), np.array([0.0, 10, 500]), fall=8.0)
    f.end, f.end_time = f.at(0.4), 10.4
    way = f.way()
    assert way[-1][0] == 10.4 and way[-1][2] == pytest.approx(200) and way[-1][3] == pytest.approx(2 + 4 - 8 * 0.08)
    # A tank driving north at 10 m/s is met where it was a third of a second earlier.
    t = np.arange(0, 20, 0.1)
    track = bw.Track(t, 0 * t, 0 * t, 10 * t, 0 * t, 0 * t, 0 * t, 0 * t)
    at = aim.poses(track, until=15.0)
    assert at(10.0).y == pytest.approx(10 * (10 - aim.LAG)) and at(16.0) is None and at(0.1) is None


def test_no_circle_in_the_stream_is_no_aim():
    assert aim.reticle(b"", bw.index(b"")) is None


def test_two_tanks_side_by_side_are_said_and_a_lost_shell_is_no_miss():
    f = aim.Flight(1, 1, 10.0, np.array([0.0, 2, 0]), np.array(aimed(0.0, 1.35, 200.0)))
    ret = aim.Reticle(np.array([9.9]), np.array([[0.0, 1.35, 200.0]]), np.array([4.0]))
    at = {v: (lambda t, x=x: aim.hp.Pose(x, 200.0, 0.0, 0.0)) for v, x in ((2, 0.0), (3, 2.2))}
    row = lambda: aim._own(f, [2, 3], at, ret, lambda v: v and f"tank {v}")  # noqa: E731
    r = row()
    # Where it ended the replay does not say: neither a hit nor a miss.
    assert (r["targetHow"], r["alsoNear"], r["hits"], r["reason"], r["endsSeen"]) == ("nearest+ambiguous", "tank 3", None, "", 0)
    f.end, f.end_time, f.hit = f.at(0.22), 10.22, {2}
    assert (row()["targetHow"], row()["hits"]) == ("hit+ambiguous", 1)
    f.hit = set()
    assert row()["hits"] == 0


def test_a_perfect_aim_never_gets_fewer_hits_than_the_aim_taken():
    from heat3d_ext_wot.aim import _chance

    # a tank only right of its middle: the aim taken (right) hits all, the middle about half
    aimed, best = _chance(lambda h, u: h > 0.0, 1.0, 0.0, 0.5, 0.0, 0.0)
    assert aimed == 1.0 and best == 1.0


def test_a_battle_with_nothing_wrong_still_gets_its_side_file_empty(match):
    # The empty file says the replay was read for influences: 3DHeat says "nothing affected this shot".
    assert match.influences is not None and match.influences.num_rows == 0
    assert match.summary["selfCheck"]["influences"]["sidecar"].endswith(".influences.parquet")
