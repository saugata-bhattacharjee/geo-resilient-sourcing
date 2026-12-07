# Geo-resilient sourcing portfolios for automotive semiconductors

Seminar project for **Strategic Sourcing and Purchasing** (Prof. Dr. Fadi Mohsen),
M.Sc. Supply Chain Management, SRH University of Applied Sciences, Cologne.
Saugata Bhattacharjee and Abhishek Gupta, winter term 2026/27.

**Research question.** How should a German Tier-1 supplier split automotive-chip
sourcing across countries to balance cost against geopolitical risk?

The project pulls open trade and risk data, simulates thousands of years of
supply shocks (Monte Carlo), and finds the sourcing mixes with the best trade-off
between expected cost and bad-case cost (CVaR, Rockafellar and Uryasev 2000).

> **Status: sprint 0.** The engine runs on demo assumptions in
> `config/assumptions.yaml`. Its numbers show how the model works; they are not results.

## Quick start (macOS)

```bash
uv sync                               # install Python and packages
uv run pytest                         # run the tests
uv run geosrc demo                    # portfolio comparison in the terminal
uv run streamlit run app/Home.py      # dashboard at http://localhost:8501
uv run geosrc ingest all              # download open data (needs internet)
uv run geosrc check                   # assumptions that still need a source
```

## Layout

| Path | What it is |
| --- | --- |
| `config/assumptions.yaml` | Every model assumption with low/base/high values and a source |
| `src/geosourcing/contracts.py` | Data contracts (Pydantic), including `RiskSignal` for the control tower |
| `src/geosourcing/ingest/` | Eurostat Comext, GPR index and US price index adapters |
| `src/geosourcing/risk/` | Import concentration (HHI) and GPR-to-probability mapping |
| `src/geosourcing/scenarios/` | Random shock years and deterministic replays (Nexperia 2025) |
| `src/geosourcing/simulate/` | Monte Carlo cost engine, VaR and CVaR |
| `src/geosourcing/optimise/` | CVaR linear programme and efficient frontier |
| `src/geosourcing/signals/` | Plug-in point for live risk signals (n8n Risk Control Tower) |
| `app/` | Streamlit dashboard |
| `docs/how-it-works.md` | The model in plain words |
| `paper/figures/` | Figures exported for the paper |

## Data sources

- Eurostat Comext, dataset DS-045409 (German imports, HS 8541 and 8542).
- Caldara, D. and Iacoviello, M. (2022). Measuring geopolitical risk. *American Economic Review*, 112(4), 1194–1225. Data from https://www.matteoiacoviello.com/gpr.htm (CC BY).
- U.S. Bureau of Labor Statistics, PPI for semiconductor and related device manufacturing, via FRED.

## Use of AI tools

Parts of this code were written with AI coding assistants and reviewed by the authors.
This is declared in the method section of the paper.
