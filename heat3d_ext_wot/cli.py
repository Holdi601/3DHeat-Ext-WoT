"""
heat3d-wot-replay <replays or folders> -o <out>

Each World of Tanks replay into `<out>/<map>/<match>.parquet`,
`<match>.match.json` and the sidecar `<match>.messages.parquet` (everything
the two do not hold whole; see docs/converters.md of 3DHeat). A match already written is skipped unless `--force`.
Exit status: 0 when every replay was converted (or skipped), 1 when any
failed, 2 when no replay was found.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__
from . import heat3d_check
from .match_name import find_in, held, ids, is_held, settle
from .replay import COLUMNS, HINTS, read_file
from .sidecar import WHAT
from .table import write, write_sidecar

SUFFIX = ".wotreplay"


def find(inputs: list[str]) -> list[Path]:
    out: list[Path] = []
    for i in inputs:
        p = Path(i)
        if p.is_dir():
            out += sorted(q for q in p.rglob(f"*{SUFFIX}") if q.is_file())
        elif p.is_file():
            out.append(p)
    return out


def main(argv: list[str] | None = None) -> int:
    # A newer release is offered, and installed only if the user says yes (notified only when nobody can be asked).
    try:
        from . import update

        update.startup("heat3d_ext_wot")
    except Exception:  # an update check never stops a conversion
        pass
    ap = argparse.ArgumentParser(prog="heat3d-wot-replay", description="World of Tanks replays into 3DHeat tables")
    ap.add_argument("replays", nargs="+", help=f"{SUFFIX} files, or folders searched for them")
    ap.add_argument("-o", "--out", required=True, help="folder to write into (a folder per map inside)")
    ap.add_argument("--force", action="store_true", help="convert again what is already written")
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = ap.parse_args(argv)
    files = find(args.replays)
    if not files:
        print(f"no {SUFFIX} files in {', '.join(args.replays)}", file=sys.stderr)
        return 2
    failed = 0
    have = held(args.out, "wot")
    for f in files:
        try:
            m = read_file(f)
            if not args.force and is_held("wot", m.name, have):
                print(f"{f.name}: already written, {next(iter(find_in(args.out, 'wot', m.name)), args.out)}")
                continue
            data, _doc = write(args.out, m.map, m.name, m.rows, COLUMNS, HINTS, m.summary)
            if m.messages is not None:
                write_sidecar(args.out, m.map, m.name, WHAT, m.messages)
            if m.influences is not None:
                write_sidecar(args.out, m.map, m.name, "influences", m.influences)
            data = settle(data, args.out, "wot")[0]
            have |= ids("wot", data.name)
            s = m.summary
            print(f"{f.name}: {s['positions']} positions of {len(s['players'])} vehicles at {s['hz']} Hz, "
                  f"{len(s['kills'])} deaths, {s['map']} ({s['clientVersion']}) -> {data}")
            heat3d_check.report(data)
        except Exception as e:  # noqa: BLE001 - one bad replay does not stop the next
            failed += 1
            print(f"{f.name}: not converted: {e}", file=sys.stderr)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
