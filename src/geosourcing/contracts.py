"""Data contracts: the shapes every input must have.

If a YAML file or an incoming signal does not match these models, loading fails
with a clear error instead of producing silent nonsense later in the model.
"""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, Field, HttpUrl, field_validator, model_validator

Status = Literal["data", "literature", "assumption", "placeholder"]
STATUS_LABELS: dict[str, str] = {
    "data": "From data",
    "literature": "From literature",
    "assumption": "Our assumption",
    "placeholder": "Placeholder",
}


class Param(BaseModel):
    """One assumption with its sensitivity range, its source and its status.

    status says where the number comes from:
      data         computed from a downloaded dataset (Comext, GPR, ...)
      literature   taken from a cited study or report
      assumption   our own judgement, stated and tested in the sensitivity analysis
      placeholder  not yet sourced; must be replaced before the code freeze
    """

    base: float
    low: float | None = None
    high: float | None = None
    source: str = "PLACEHOLDER"
    status: Status = "placeholder"
    unit: str = ""

    @model_validator(mode="after")
    def _range_contains_base(self) -> Param:
        lo = self.low if self.low is not None else self.base
        hi = self.high if self.high is not None else self.base
        if not lo <= self.base <= hi:
            raise ValueError(f"base {self.base} must lie within [{lo}, {hi}]")
        return self

    @model_validator(mode="after")
    def _placeholder_source_means_placeholder(self) -> Param:
        if self.source.upper().startswith("PLACEHOLDER"):
            self.status = "placeholder"
        return self

    @property
    def is_placeholder(self) -> bool:
        return self.status == "placeholder"


BUYER_PARAMS = ("safety_stock_weeks", "holding_cost_rate", "shortage_cost_per_unit", "outage_sigma")
COUNTRY_PARAMS = ("price", "p_disruption", "outage_weeks_median")
BLOC_PARAMS = ("p_disruption", "outage_weeks_median")


class Buyer(BaseModel):
    demand_units: float = Field(gt=0)
    safety_stock_weeks: Param
    holding_cost_rate: Param
    shortage_cost_per_unit: Param
    outage_sigma: Param


class Country(BaseModel):
    name: str
    price: Param
    p_disruption: Param
    outage_weeks_median: Param
    max_share: float = Field(default=1.0, ge=0, le=1)
    shoring: str = ""

    @field_validator("p_disruption")
    @classmethod
    def _probability(cls, v: Param) -> Param:
        for x in (v.base, v.low, v.high):
            if x is not None and not 0 <= x <= 1:
                raise ValueError("p_disruption values must be between 0 and 1")
        return v


class Bloc(BaseModel):
    name: str
    members: list[str]
    p_disruption: Param
    outage_weeks_median: Param


class Replay(BaseModel):
    name: str
    description: str = ""
    outage_weeks: dict[str, float]
    source: str = ""


class SimulationSettings(BaseModel):
    n_years: int = Field(default=10_000, ge=100)
    seed: int = 42
    cvar_alpha: float = Field(default=0.95, gt=0, lt=1)


class GprLink(BaseModel):
    """How the Geopolitical Risk index scales the yearly cutoff probabilities."""

    enabled: bool = True
    beta: float = Field(default=1.0, ge=0)
    floor: float = Field(default=0.5, gt=0, le=1)
    cap: float = Field(default=3.0, ge=1)
    recent_months: int = Field(default=12, ge=1)
    baseline_years: int = Field(default=10, ge=1)


class Assumptions(BaseModel):
    meta: dict
    buyer: Buyer
    countries: dict[str, Country]
    blocs: dict[str, Bloc] = {}
    portfolios: dict[str, dict[str, float]] = {}
    replays: dict[str, Replay] = {}
    simulation: SimulationSettings = SimulationSettings()
    gpr_link: GprLink = GprLink()

    @model_validator(mode="after")
    def _references_exist(self) -> Assumptions:
        codes = set(self.countries)
        for key, bloc in self.blocs.items():
            unknown = set(bloc.members) - codes
            if unknown:
                raise ValueError(f"bloc '{key}' names unknown countries {sorted(unknown)}")
        for name, mix in self.portfolios.items():
            unknown = set(mix) - codes
            if unknown:
                raise ValueError(f"portfolio '{name}' names unknown countries {sorted(unknown)}")
            if abs(sum(mix.values()) - 1) > 1e-6:
                raise ValueError(f"portfolio '{name}' shares sum to {sum(mix.values())}, not 1")
        for key, rep in self.replays.items():
            unknown = set(rep.outage_weeks) - codes
            if unknown:
                raise ValueError(f"replay '{key}' names unknown countries {sorted(unknown)}")
        return self

    @property
    def codes(self) -> list[str]:
        return list(self.countries)

    def params(self) -> dict[str, Param]:
        """Every Param in the file, keyed by its path (e.g. countries.CN.price)."""
        out: dict[str, Param] = {}
        for field in BUYER_PARAMS:
            out[f"buyer.{field}"] = getattr(self.buyer, field)
        for code, c in self.countries.items():
            for field in COUNTRY_PARAMS:
                out[f"countries.{code}.{field}"] = getattr(c, field)
        for key, b in self.blocs.items():
            for field in BLOC_PARAMS:
                out[f"blocs.{key}.{field}"] = getattr(b, field)
        return out

    def placeholders(self) -> list[str]:
        """Paths of every assumption still marked as a placeholder."""
        return [path for path, p in self.params().items() if p.is_placeholder]


# ---------------------------------------------------------------------------
# Risk signals: the plug-in contract for the n8n Risk Control Tower (and others)
# ---------------------------------------------------------------------------


class SignalCategory(StrEnum):
    export_control = "export_control"
    sanction = "sanction"
    conflict = "conflict"
    logistics = "logistics"
    natural_hazard = "natural_hazard"
    supplier = "supplier"
    other = "other"


class RiskSignal(BaseModel):
    """One observed risk event for one country.

    A control tower (for example an n8n workflow) produces these rows. The model
    turns active signals into a higher disruption probability; see
    `geosourcing.signals.apply_signals`.
    """

    signal_id: str
    observed_at: datetime
    country: str = Field(min_length=2, max_length=3, description="ISO code or model code, e.g. CN")
    category: SignalCategory
    severity: float = Field(ge=0, le=1)
    confidence: float = Field(ge=0, le=1)
    source: str
    url: HttpUrl | None = None
    expires_at: datetime | None = None

    def is_active(self, at: datetime) -> bool:
        if self.observed_at > at:
            return False
        return self.expires_at is None or self.expires_at >= at
