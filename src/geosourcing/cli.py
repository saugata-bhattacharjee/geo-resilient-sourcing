"""Command line: `uv run geosrc <command>`.

geosrc demo                 compare the named portfolios and print the frontier
geosrc ingest all           download Comext, GPR and the price index
geosrc ingest comext        German chip imports (annual; --monthly for monthly)
geosrc ingest gpr [--file]  Geopolitical Risk index (or a file you downloaded)
geosrc ingest ppi           US semiconductor producer prices
geosrc ingest statista      read the Statista XLSX files saved in data/raw/statista/
geosrc ingest emdat         read the EM-DAT XLSX file saved in data/raw/emdat/
geosrc check                status of every model number and what the data adds
"""

from __future__ import annotations

import argparse
import sys

import pandas as pd


def _demo(args) -> None:
    from geosourcing.derive import load_model
    from geosourcing.model import build_inputs
    from geosourcing.optimise import efficient_frontier
    from geosourcing.scenarios import sample_outages
    from geosourcing.simulate import summarise

    a, _ = load_model()
    m = build_inputs(a)
    F = sample_outages(m, a.simulation.n_years, a.simulation.seed)
    pd.set_option("display.width", 160)
    print(f"Work in progress: {len(a.placeholders())} numbers are placeholders, not results.\n")
    summary = summarise(m, F, a.portfolios, a.simulation.cvar_alpha)
    rounding = {"expected_cost": 0, "var": 0, "cvar": 0, "p_shortage": 3}
    print(summary.round(rounding).to_string(index=False))
    print("\nEfficient frontier (shares per country):")
    print(
        efficient_frontier(m, F, a.simulation.cvar_alpha, n_points=6)
        .round(3)
        .to_string(index=False)
    )


def _ingest(args) -> None:
    import warnings

    from geosourcing.ingest import comext, emdat, gpr, ppi, statista
    from geosourcing.ingest.store import refresh_catalogue

    warnings.filterwarnings("ignore", message="Workbook contains no default style")
    jobs = {
        "comext": lambda: comext.run("M" if args.monthly else "A"),
        "gpr": lambda: gpr.run(args.file),
        "ppi": ppi.run,
        "statista": statista.run,  # reads saved files; not part of "all" (nothing to download)
        "emdat": emdat.run,  # same: saved by hand after registration
    }
    names = ["comext", "gpr", "ppi"] if args.source == "all" else [args.source]
    failed = []
    for name in names:
        print(f"-> {name} ...", flush=True)
        try:
            df = jobs[name]()
            print(f"   ok: {len(df):,} rows")
        except Exception as exc:  # report and continue with the next source
            failed.append(name)
            print(f"   FAILED: {exc}")
    print("Tables:", ", ".join(refresh_catalogue()) or "none")
    if failed:
        sys.exit(f"Failed: {', '.join(failed)}. Send the message above to your teammate or Claude.")


def _check(args) -> None:
    from geosourcing.config import load_assumptions
    from geosourcing.derive import load_model, parameter_table

    a = load_assumptions()
    table = parameter_table(a)
    print(f"{len(table)} model numbers by status:")
    for status, n in table["status"].value_counts().items():
        print(f"  {status:<16}{n}")
    todo = a.placeholders()
    print(f"\n{len(todo)} still need a source:")
    for path in todo:
        print("  -", path)
    _, links = load_model()
    if links.notes:
        print("\nAdded from the downloaded data:")
        for note in links.notes:
            print("  -", note)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="geosrc", description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("demo").set_defaults(func=_demo)
    sub.add_parser("check").set_defaults(func=_check)
    ing = sub.add_parser("ingest")
    ing.add_argument("source", choices=["all", "comext", "gpr", "ppi", "statista", "emdat"])
    ing.add_argument("--monthly", action="store_true", help="Comext monthly instead of annual")
    ing.add_argument("--file", help="GPR Excel file downloaded by hand")
    ing.set_defaults(func=_ingest)
    args = parser.parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
