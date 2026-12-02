"""Command line: `debitlab dev`, `debitlab heldout`, `debitlab report`, `debitlab snapshot`, `debitlab serve`."""

from __future__ import annotations

import argparse
import json
import sys

from debitlab.core.settings import ROOT


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(prog="debitlab", description="Debit success lab")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("dev", help="run the dev seeds (for tuning)")
    h = sub.add_parser("heldout", help="run the held-out seeds once")
    h.add_argument("--force", action="store_true", help="rebuild a lost results file even though the run is locked")
    sub.add_parser("report", help="write held-out results into README.md")
    sub.add_parser("snapshot", help="write ui/public/snapshot.json from held-out results")
    s = sub.add_parser("serve", help="run the API")
    s.add_argument("--port", type=int, default=8080)
    a = p.parse_args(argv)

    if a.cmd == "dev":
        from debitlab.lab.experiments import run_split

        out = run_split("dev")
        keys = ("collected_share", "recovered_share", "attempts_per_failure", "cancellations_per_1k_failures", "net_per_10k_collections")
        print(json.dumps({d: {k: round(v[k], 4) for k in keys} for d, v in out["collections"].items()}, indent=1))
    elif a.cmd == "heldout":
        if (ROOT / "results" / "heldout.lock.json").exists() and not a.force:
            sys.exit("held-out run is locked; it runs once (use --force only to rebuild a lost file)")
        from debitlab.lab.experiments import run_split

        run_split("heldout")
        print("results/heldout.json written; run `python scripts/lock.py` once to seal it", file=sys.stderr)
    elif a.cmd == "report":
        from debitlab.lab.report import write_readme

        write_readme(json.loads((ROOT / "results" / "heldout.json").read_text()))
    elif a.cmd == "snapshot":
        from debitlab.lab.snapshot import write_snapshot

        write_snapshot()
    elif a.cmd == "serve":
        import uvicorn

        from debitlab.api.app import app

        uvicorn.run(app, host="0.0.0.0", port=a.port)


if __name__ == "__main__":
    main()
