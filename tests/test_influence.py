"""Influences of the own tank's crew: synthetic `module` rows, no replay needed."""

from heat3d_ext_wot import influence as infl
from heat3d_ext_wot import replay


def mod(t, part, state, by="E"):
    return {"match": "m", "map": "x", "time": t, "battleTime": t, "event": "module", "player": "Me", "team": "1",
            "vehicle": "tank", "entity": 5, "partName": part, "moduleState": state, "other": by}


def test_a_crew_member_out_until_he_is_back_and_its_change_not_said():
    rows = infl.rows([mod(10, "crew_2", "out"), mod(40, "crew_2", "repaired", by=None)])
    assert [(r["inflId"], r["inflName"], r["inflFrom"], r.get("inflTo"), r["inflEffect"], r["inflWhat"]) for r in rows] == [
        ("crew_2:out", "Crew member 2 knocked out", 10.0, 40.0, 0, "")]
    assert rows[0]["inflBy"] == "E" and "inflSizeSource" not in rows[0]


def test_tracks_and_numbered_parts_give_no_row():
    assert infl.rows([mod(1, "track_l", "out"), mod(2, "module_7", "damaged")]) == []


def test_the_side_file_has_the_format_and_the_tables_keys():
    rows = infl.rows([mod(10, "crew_1", "damaged")])
    t = infl.table_of(rows)
    assert t.schema.metadata[infl.FORMAT_KEY] == b"4"
    assert {"time", "player", "entity", "inflId", "inflFrom", "inflTo"} <= set(t.column_names)
    c = infl.check(rows, "m.influences.parquet")
    assert c["count"] == 1 and "crew-role" in c["notRecorded"]


def test_the_main_table_has_no_influence_columns():
    assert not any(c.startswith("infl") for c in replay.COLUMNS)
