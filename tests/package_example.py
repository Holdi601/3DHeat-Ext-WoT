"""The made-up example the packed program runs on a clean machine (tools/check_package.py): a battle becomes a match."""

from __future__ import annotations

from pathlib import Path

from test_wot import replay


def make(folder: Path) -> dict:
    (folder / "battle.wotreplay").write_bytes(replay())
    return {"run": [["info", "battle.wotreplay", "--json"], ["convert", "battle.wotreplay", "-o", "out"]],
            "expect": ["out/*/*123456789.parquet", "out/*/*123456789.match.json"]}
