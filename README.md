# Geo-resilient sourcing portfolios for automotive semiconductors

[![CI](https://github.com/saugata-bhattacharjee/geo-resilient-sourcing/actions/workflows/ci.yml/badge.svg)](https://github.com/saugata-bhattacharjee/geo-resilient-sourcing/actions/workflows/ci.yml)
[![Open the dashboard](https://static.streamlit.io/badges/streamlit_badge_black_white.svg)](https://geo-resilient-sourcing.streamlit.app/)

**Live dashboard:** https://geo-resilient-sourcing.streamlit.app/ (invite-only; ask the authors for access).
It updates by itself after every push to `main`.

Seminar project for **Strategic Sourcing and Purchasing** (Prof. Dr. Fadi Mohsen),
M.Sc. Supply Chain Management, SRH University of Applied Sciences, Cologne.
Saugata Bhattacharjee and Abhishek Gupta, winter term 2026/27.

**Research question.** How should a German Tier-1 automotive supplier split its purchases of
discrete semiconductors across supplier regions to balance normal-year cost against the cost
of a bad year, after the Nexperia crisis of October 2025?

**Method.** Open trade and risk data, a catalogue of 8 real chip cutoffs (2011–2025), a Monte
Carlo simulation of 10,000 years, and a CVaR linear programme (Rockafellar and Uryasev, 2000)
that finds the best mix for a chosen level of caution. A Streamlit dashboard explains every
step in plain language.

## Main results

View B (supplier and carmaker profit lost per missing chip), today's geopolitical tension,
10,000 simulated years, CVaR at 95%, weight on bad years 60%.

| Mix | Normal year | Bad year (CVaR 95%) | Years with missing chips |
| --- | --- | --- | --- |
| All China | €1.65M | €7.17M | 14.2% |
| Germany 2025 (today) | €1.60M | €4.35M | 10.4% |
| Best mix | €1.64M | €3.94M | 7.5% |

- The best mix buys about 18 points less from China (31% → 14%) and more from the
  Philippines, the US and the EU. It costs 2.3% more in a normal year and 9% less in a bad year.
- It beats today's mix in a bad year in **all 56** sensitivity runs; the exact shares move.
- Safety stock absorbs short cutoffs (Nexperia 2025 cost today's mix nothing extra);
  diversification pays in long ones (six months without China: €3.74M today, €1.76M best mix).
  No mix helps against a pandemic that hits every region at once.

These are comparisons of mixes under stated assumptions, not forecasts.

## Run it

```bash
uv sync                               # install Python 3.12 and the exact package versions
uv run pytest                         # 68 tests, including every dashboard page
uv run streamlit run app/Home.py      # dashboard at http://localhost:8501
uv run geosrc demo                    # the efficient frontier in the terminal
uv run geosrc check                   # every input with its source and status
uv run geosrc ingest all              # refresh the open data (needs internet)
```

Or in the browser: **Code → Codespaces → Create codespace**. The dashboard opens by itself.

## The dashboard

![Start page: the question, the answer and the headline numbers](docs/images/start.jpg)

| Page | Question it answers |
| --- | --- |
| Start here | The question, the answer, and the Nexperia replay |
| 1 · Where our chips come from | How concentrated are Germany's imports? |
| 2 · How often supply breaks | How often and how long is chip supply cut, per region? |
| 3 · The best way to buy | Which mix balances normal-year and bad-year cost? |
| 4 · What if? | Does the advice hold in stress years and when inputs change? |
| How the model works | The method, step by step |
| Sources & numbers | Every input with its source, range and status |

| The best way to buy | What if? Seven bad years replayed |
| --- | --- |
| ![Today's mix against the best mix](docs/images/best-mix.jpg) | ![Cost of seven stress years for three mixes](docs/images/stress-years.jpg) |

## Layout

| Path | What it is |
| --- | --- |
| `config/assumptions.yaml` | Every model input with low, base and high values, unit, status and source |
| `config/disruptions.yaml` | The disruption catalogue: 8 events with dates, weeks and sources |
| `config/cost_inputs.yaml` | Inputs for price per chip and cost of a missing chip |
| `src/geosourcing/ingest/` | Readers for Eurostat Comext, the GPR index, BLS, Statista and EM-DAT |
| `src/geosourcing/risk/` | Disruption catalogue estimator, hazards, cost derivation, concentration |
| `src/geosourcing/scenarios/` | Random cutoff years and fixed replays |
| `src/geosourcing/simulate/` | Cost of each year, VaR and CVaR |
| `src/geosourcing/optimise/` | CVaR linear programme and efficient frontier |
| `src/geosourcing/analysis/` | Stress tests, sensitivity (tornado) and robustness |
| `src/geosourcing/signals/` | Plug-in point for live risk signals (Risk Control Tower) |
| `app/` | Streamlit dashboard; `src/geosourcing/app_ui.py` holds its design kit |
| `tests/` | Automated tests, run on every push by GitHub Actions |

## Data and licences

| Data | Licence | In this repository |
| --- | --- | --- |
| Eurostat Comext DS-045409 (German imports, HS 8541 discretes without LEDs and solar) | Open (Eurostat reuse policy) | Yes, `data/processed/` |
| Geopolitical Risk index, Caldara and Iacoviello (2022), matteoiacoviello.com/gpr.htm | Open, cite the source | Yes |
| US producer price index, semiconductors (BLS PCU33443344, via FRED) | Public domain | Yes |
| Statista (SRH library licence): chip prices, margins, shortage losses | Licensed | **No.** The values used are in `config/` with their sources |
| EM-DAT, CRED / UCLouvain | Non-commercial, no redistribution | **No.** Cross-check only |

The online version of the dashboard therefore shows the Statista and EM-DAT tables as
"local version only". The model itself runs fully without them.


