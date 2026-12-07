import pytest

from geosourcing.config import load_assumptions
from geosourcing.model import build_inputs
from geosourcing.scenarios import sample_outages


@pytest.fixture(scope="session")
def assumptions():
    return load_assumptions()


@pytest.fixture(scope="session")
def inputs(assumptions):
    return build_inputs(assumptions)


@pytest.fixture(scope="session")
def outages(inputs):
    return sample_outages(inputs, n_years=4000, seed=7)
