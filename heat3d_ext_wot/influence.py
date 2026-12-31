"""
What helped or hindered a tank's gun in a World of Tanks replay: the side file `<match>.influences.parquet` (role
`influences` in the match's .3dheat, 3DHeat's docs/influences.md), never rows of the main table.

What the replay names, and so what becomes a row: a crew member of the recording player's tank (after it is lost,
of the tank it watches) hurt and knocked out until he is back (the `module` rows, `crew_<n>`). The replay numbers the
crew member but does not say who he is (gunner, loader, commander ...): which number is which is in the game's own
files, which are not read. So the row says a crew member was out and does not say what it changed (`inflEffect` 0,
`inflWhat` empty).

Not in the replay, or not read (`selfCheck.influences.notRecorded`): which crew member it was; the gun, the turret
ring or the optics damaged (the replay sends only a part's number); stun; equipment, consumables, crew skills and
perks; anything of other tanks than the own; the spread while moving or turning (the positions are in the table, the
tank's dispersion factors are in the game's files). The aiming circle the game drew for the own tank, the sum of all
of it, is in the table (`aimRadius` on the own `position` rows): measured, not an influence row.
"""

from __future__ import annotations

import re
from typing import Any, Iterable

from . import heat3d_influence as hi

EVENT = hi.EVENT
#: The parquet key the row format's version is written under, and the version (influence-rows draft 4).
FORMAT_KEY = b"heat3d.influences.version"
FORMAT = b"4"
NOT_RECORDED = ("crew-role", "gun-damaged", "turret-drive-damaged", "optics-damaged", "stunned", "equipment",
                "consumables", "crew-skills", "other-tanks", "moving-spread")
#: The side file's key columns, as the main table has them: the same time base and unit keys.
KEYS = {"match": "s", "map": "s", "time": "d", "battleTime": "f", "event": "s", "player": "s", "team": "s",
        "vehicle": "s", "entity": "l"}

_CREW = re.compile(r"^crew_(\d+)$")


def rows(modules: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """
    The influence rows from the `module` rows: one per crew member and state (`damaged` hurt, `out` knocked out), from
    the change to the next change of the same crew member of the same tank, open at the end.
    """
    out: list[dict[str, Any]] = []
    open_: dict[tuple[Any, str], dict[str, Any]] = {}
    for m in sorted(modules, key=lambda r: float(r["time"])):
        part, state = str(m.get("partName") or ""), str(m.get("moduleState") or "")
        crew = _CREW.match(part)
        if not crew:
            continue
        key = (m.get("entity") if m.get("entity") is not None else m.get("player"), part)
        t = float(m["time"])
        had = open_.pop(key, None)
        if had is not None:
            had["inflTo"] = t
        if state not in ("damaged", "out"):
            continue
        name = f"Crew member {crew.group(1)} {'knocked out' if state == 'out' else 'hurt'}"
        infl = hi.Influence(f"{part}:{state}", name, "crew", hi.UNSAID, "", source="recorded")
        row = {k: m.get(k) for k in KEYS if k != "event"}
        row.update(time=t, event=EVENT, **hi.row(infl, hi.Span(t, None)), inflBy=str(m.get("other") or ""))
        if not row["inflBy"]:
            del row["inflBy"]
        open_[key] = row
        out.append(row)
    return out


def table_of(rows_: list[dict[str, Any]]) -> Any:
    """The side file `<match>.influences.parquet`, with the row format's version in its metadata."""
    import pyarrow as pa

    kinds = {"s": pa.string(), "d": pa.float64(), "f": pa.float64(), "i": pa.int32(), "l": pa.int64()}
    cols = {**KEYS, **{k: ("d" if v == "f" else v) for k, v in hi.COLUMNS.items()}}
    t = pa.table({k: pa.array([None if r.get(k) is None else (str(r[k]) if v == "s" else r[k]) for r in rows_],
                              kinds[v]) for k, v in cols.items()})
    return t.replace_schema_metadata({FORMAT_KEY: FORMAT})


def check(rows_: list[dict[str, Any]], sidecar: str) -> dict[str, Any]:
    """`selfCheck.influences`: rows per id, what the replay does not hold, the file and its format."""
    return {**hi.check(rows_, NOT_RECORDED), "sidecar": sidecar, "count": len(rows_), "format": FORMAT.decode()}
