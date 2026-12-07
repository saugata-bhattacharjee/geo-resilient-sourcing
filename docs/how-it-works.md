# How the model works, in plain words

## 1. The question

A German Tier-1 supplier buys one kind of chip, for example discrete
semiconductors (diodes, transistors). It can buy from several countries. Cheap
countries can be risky: a government can block exports, as China did with
Nexperia's plant in October 2025. How should the buyer split its volume?

## 2. What goes in

For each country (`config/assumptions.yaml`):

- **price** per chip,
- **cutoff chance**: probability of a cutoff in a given year,
- **median outage**: how many weeks a cutoff typically lasts,
- **max share**: how much the country can supply at most.

For the buyer: yearly demand, **safety stock** in weeks, holding cost, and the
**cost of a missing chip** (lost production after spot buying).

**Bloc shocks** hit several countries in the same year, for example a regional
security crisis in East Asia. They matter because spreading volume across two
countries does not help if one event hits both.

## 3. Monte Carlo: random years

The computer plays 10,000 possible years. In each year it rolls the dice for
every country and every bloc. If a cutoff happens, it also draws how long it
lasts (most are short, a few are very long). The result is a table with one row
per year: which share of the year each country delivered nothing.

Every portfolio is tested on the **same** 10,000 years, so differences come from
the portfolio, not from luck.

## 4. Cost of one year

    buying cost  = demand × average price of the mix (plus holding the safety stock)
    missing chips = chips not delivered − safety stock (never below zero)
    year's cost  = buying cost + missing chips × cost of a missing chip

## 5. Two scores per portfolio

- **Expected cost**: the average over all years.
- **CVaR (95%)**: the average of the worst 5% of years. It answers "when it goes
  badly, how badly on average?"

## 6. The optimiser

Instead of only testing portfolios we invent, the optimiser searches all mixes.
It minimises a blend of expected cost and CVaR. A weight of 0 means "cheapest on
average", 1 means "safest in bad years". Rockafellar and Uryasev (2000) showed
that this becomes a linear programme, which solvers handle quickly even with
10,000 years. Repeating it for weights 0 to 1 draws the **efficient frontier**:
for each cost level, the lowest bad-case cost possible.

## 7. Known simplifications (v0)

These are listed so the paper can state them, and some will be refined:

1. The buyer pays for chips it did not receive (no refund).
2. Other suppliers cannot ramp up during a cutoff (no surge capacity).
3. Safety stock covers one cutoff per year.
4. Country cutoffs are independent apart from the bloc shocks.
5. All numbers in the assumptions file are placeholders until sprint 2.

## 8. Plug-in for the control tower

The n8n Risk Control Tower can send risk signals (country, category, severity,
confidence) as JSON files into `data/signals/`. Active signals raise a country's
cutoff chance by a documented rule (`signals/__init__.py`). See
`data/signals/example_signals.json` for the format.

## 9. What the first real data showed (Dec 2026)

1. **HS 8541 holds solar modules and LEDs.** At four digits, China's 8541
   imports were worth about EUR 12 per kg and the Netherlands' about EUR 3 per
   kg, against EUR 400 to 1,300 per kg for real chips. The downloader now
   fetches the chip sub-headings (8541.10 to 8541.30, 8541.50 to 8541.90) and
   leaves out 8541.4x.
2. **The GPR index cannot be compared across countries.** Ranked against each
   other, the US came out as the riskiest supplier. The model now compares each
   country with its own 10-year average (`risk/country_risk.py`).
3. **Taiwan supplies about a fifth of Germany's integrated circuits** (21% in
   2025), more than any other partner. The model has no Taiwan yet.
4. **Comext origin versus consignment.** EU partners are recorded as the member
   state goods were sent from, so "Netherlands" includes Asian chips routed
   through Dutch hubs.
