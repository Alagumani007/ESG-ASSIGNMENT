import pytest
from calculations.carbon_calculator import calculate
from calculations.unit_converter import convert

def test_electricity():
    assert calculate("electricity", 1000, "MWh", "FY2024-25")["tco2e"] == 710.0

def test_diesel():
    assert calculate("diesel", 1000, "L")["tco2e"] == pytest.approx(2.662, abs=0.001)

def test_units():
    assert convert(2, "MWh", "kWh") == 2000
    with pytest.raises(ValueError):
        convert(1, "kg", "kWh")

def test_no_factor_means_no_number():
    with pytest.raises(ValueError):
        calculate("electricity", 100, "kWh", "FY2019-20")

def test_custom_factor_needs_source():
    with pytest.raises(ValueError):
        calculate("diesel", 1, "L", custom_factor=3.0)
