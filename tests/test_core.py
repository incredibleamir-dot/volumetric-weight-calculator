"""Tests for the CBM / volumetric-weight calculations."""

import pytest

from cbm_calculator import (
    AIR_DIVISORS,
    DIMENSIONS_TO_METERS,
    LineItem,
    WEIGHTS_TO_KG,
    compute,
    format_summary,
)


def test_cbm_single_box_cm():
    # 50 x 40 x 40 cm = 0.08 m3 per box; x120 = 9.6 m3.
    r = compute([LineItem(qty=120, length=50, width=40, height=40, weight=15)])
    assert r.total_cbm == pytest.approx(9.6)


def test_gross_weight_kg():
    r = compute([LineItem(qty=120, length=50, width=40, height=40, weight=15)])
    assert r.gross_weight_kg == pytest.approx(120 * 15)


def test_air_volumetric_weight_divisor_6000():
    # volume of one box = 50*40*40 = 80_000 cm3; x120 = 9_600_000 cm3.
    # /6000 = 1600 kg.
    r = compute([LineItem(qty=120, length=50, width=40, height=40, weight=15)])
    assert r.volumetric_weight_kg == pytest.approx(1600.0)


def test_air_divisor_5000():
    r = compute([LineItem(qty=5, length=60, width=40, height=40, weight=10)],
                air_divisor=5000)
    # per box 96_000 cm3; x5 = 480_000 / 5000 = 96 kg
    assert r.volumetric_weight_kg == pytest.approx(96.0)


def test_chargeable_is_max_of_gross_and_volumetric():
    # per box: 50*40*40 = 80_000 cm3 /6000 = 13.333 kg volumetric
    heavy = compute(
        [LineItem(qty=1, length=50, width=40, height=40, weight=100)]
    )  # vol 13.33 kg, gross 100 kg
    assert heavy.chargeable_air_kg == pytest.approx(100.0)

    light = compute(
        [LineItem(qty=1, length=50, width=40, height=40, weight=10)]
    )  # vol 13.33 kg, gross 10 kg
    assert light.volumetric_weight_kg == pytest.approx(80_000 / 6000)
    assert light.chargeable_air_kg == pytest.approx(80_000 / 6000)


def test_multi_line_totals_sum():
    top = [LineItem(qty=10, length=100, width=100, height=100, weight=50),
           LineItem(qty=5, length=100, width=100, height=100, weight=50)]
    r = compute(top)
    assert r.total_cbm == pytest.approx(15.0)   # 10 + 5
    assert r.gross_weight_kg == pytest.approx(750.0)


def test_lcl_tons_and_cbm():
    r = compute([LineItem(qty=120, length=50, width=40, height=40, weight=15)])
    assert r.lcl_chargeable_cbm == pytest.approx(9.6)
    assert r.lcl_gross_tons == pytest.approx(1800.0 / 1000.0)


def test_units_conversion_inches_and_lb():
    # 1 cu ft of water approx; just verify conversion factors compose.
    assert DIMENSIONS_TO_METERS["in"] == pytest.approx(0.0254)
    assert WEIGHTS_TO_KG["lb"] == pytest.approx(0.45359237)
    # 1 inch cube * 100 pieces: 0.0254^3 * 100 m3
    r = compute([LineItem(qty=100, length=1, width=1, height=1, weight=2.2)],
                dim_unit="in", weight_unit="lb")
    assert r.total_cbm == pytest.approx(0.0254 ** 3 * 100)
    assert r.gross_weight_kg == pytest.approx(2.2 * 0.45359237 * 100)


def test_zero_qty_ignored():
    r = compute([LineItem(qty=0, length=50, width=40, height=40, weight=10),
                 LineItem(qty=1, length=50, width=40, height=40, weight=3)])
    assert r.total_cbm == pytest.approx(0.08)
    assert r.gross_weight_kg == pytest.approx(3.0)


def test_unknown_units_raise():
    with pytest.raises(ValueError):
        compute([LineItem(1, 1, 1, 1, 1)], dim_unit="yards")
    with pytest.raises(ValueError):
        compute([LineItem(1, 1, 1, 1, 1)], weight_unit="stone")


def test_invalid_divisor_raises():
    with pytest.raises(ValueError):
        compute([LineItem(1, 1, 1, 1, 1)], air_divisor=4000)
    assert AIR_DIVISORS == (6000, 5000)


def test_negative_dimension_raises():
    with pytest.raises(ValueError):
        compute([LineItem(1, -5, 10, 10, 10)])


def test_format_summary_is_multiline_and_readable():
    r = compute([LineItem(qty=120, length=50, width=40, height=40, weight=15)],
                air_divisor=6000)
    text = format_summary(r, 6000)
    assert "Total CBM" in text
    assert "Air chargeable" in text
    assert "9.600" in text
    assert text.count("\n") > 3
    # per-line dimensions are included
    assert "120 pc x 50 cm x 40 cm x 40 cm" in text


def test_format_summary_uses_selected_units():
    r = compute([LineItem(qty=2, length=10, width=8, height=6, weight=4)],
                dim_unit="in", weight_unit="lb", air_divisor=6000)
    text = format_summary(r, 6000)
    assert "2 pc x 10 in x 8 in x 6 in" in text
    assert "4 lb/unit" in text


def test_sample_cube_matches_manual():
    # A single 1 m cube = 1.0 CBM; weight 0 -> chargeable = volumetric.
    r = compute([LineItem(qty=1, length=100, width=100, height=100,
                          weight=0)])  # cm
    assert r.total_cbm == pytest.approx(1.0)
    assert r.volumetric_weight_kg == pytest.approx(1_000_000 / 6000)
    assert r.chargeable_air_kg == pytest.approx(1_000_000 / 6000)