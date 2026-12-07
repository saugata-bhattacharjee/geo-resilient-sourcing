# Notes for coding agents

This repo supports an 8,000-word seminar paper. The paper is 80% of the grade;
the code exists to produce defensible results and figures for it. Prefer small,
tested, explainable changes over clever ones. The two students are learning
Python, so explain what you change in plain words.

## Commands

- `uv sync`: install. `uv run pytest`: tests. `uv run ruff check .`: lint.
- `uv run geosrc demo`: quick end-to-end run. `uv run geosrc check`: open assumptions.
- `uv run streamlit run app/Home.py`: dashboard.

## Rules

1. **No numbers in code.** Every assumption lives in `config/assumptions.yaml`
   with `base`, `low`, `high` and a `source`. Placeholders start with "PLACEHOLDER".
2. **The engine never reads files.** `model.build_inputs` turns YAML into arrays;
   `scenarios`, `simulate` and `optimise` only take arrays. Keep it that way so the
   sensitivity analysis can rerun everything with changed inputs.
3. **Same scenarios for every portfolio.** Compare portfolios on one outage matrix
   `F` (common random numbers). Never resample per portfolio.
4. **CVaR is defined once** in `simulate/metrics.py` and must match the LP in
   `optimise/cvar_lp.py`. A test checks this; keep it passing.
5. **Data is traceable.** Ingest code saves the raw download (dated) and a clean
   Parquet table. Never edit processed data by hand.
6. **External signals enter only through `signals/`** and the `RiskSignal`
   contract. The n8n Risk Control Tower connects there later.
7. Every new function gets a test. Run tests and ruff before finishing.

## Units

Costs in EUR per year. `F[s, i]` is the share of year `s` in which country `i`
delivers nothing (0 to 1). Weights `w` are shares of yearly volume and sum to 1.
