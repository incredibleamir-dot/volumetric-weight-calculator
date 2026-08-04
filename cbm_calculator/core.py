"""CBM and volumetric-weight calculation for freight shipments.

Pure math, no external dependencies.  All inputs are in physical length/weight
units (globally selected) and are converted internally to meters / kilograms.

Definitions
-----------
* **CBM** (cubic meter)  = length * width * height, times the quantity of items.
* **Gross weight**       = sum(quantity * weight per item).
* **Air volumetric weight** = total volume in cm3 / divisor.
  The IATA standard divisor for international air freight is 6000
  (5000 is used for domestic / e-commerce in some regions).
* **Air chargeable weight** = max(gross weight, volumetric weight).
* **LCL** is typically charged on the greater of volume (CBM) and weight,
  expressed here as gross tonnage (1000 kg = 1 metric ton).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Tuple, Union

__all__ = [
    "LineItem",
    "Result",
    "DIMENSIONS_TO_METERS",
    "WEIGHTS_TO_KG",
    "AIR_DIVISORS",
    "compute",
    "format_summary",
]

#: Supported physical units and their conversion to meters.
DIMENSIONS_TO_METERS: Dict[str, float] = {
    "cm": 1.0 / 100.0,
    "m": 1.0,
    "in": 0.0254,
}

#: Supported weight units and their conversion to kilograms.
WEIGHTS_TO_KG: Dict[str, float] = {
    "kg": 1.0,
    "lb": 0.45359237,
}

#: Allowed air volumetric-weight divisors (cm3 per kg).
AIR_DIVISORS: Tuple[int, ...] = (6000, 5000)

Numeric = Union[int, float]


@dataclass
class LineItem:
    """A single shipping line: identical items with the same dimensions."""

    qty: int
    length: Numeric
    width: Numeric
    height: Numeric
    weight: Numeric


@dataclass
class Result:
    """Aggregated freight measurements for a shipment."""

    total_cbm: float
    gross_weight_kg: float
    volumetric_weight_kg: float
    chargeable_air_kg: float
    lcl_chargeable_cbm: float
    lcl_gross_tons: float
    dim_unit: str
    weight_unit: str
    items: list


def _to_positive(value: Numeric, label: str) -> float:
    number = float(value)
    if number < 0:
        raise ValueError(f"{label} cannot be negative")
    return number


def _cbm_of(line: LineItem, dim_unit: str) -> float:
    l = _to_positive(line.length, "length") * DIMENSIONS_TO_METERS[dim_unit]
    w = _to_positive(line.width, "width") * DIMENSIONS_TO_METERS[dim_unit]
    h = _to_positive(line.height, "height") * DIMENSIONS_TO_METERS[dim_unit]
    return l * w * h * max(int(line.qty), 0)


def compute(
    lines,
    dim_unit: str = "cm",
    weight_unit: str = "kg",
    air_divisor: int = 6000,
) -> Result:
    """Compute totals for a shipment described by *lines*.

    Args:
        lines: Iterable of :class:`LineItem`.
        dim_unit: One of :data:`DIMENSIONS_TO_METERS` keys.
        weight_unit: One of :data:`WEIGHTS_TO_KG` keys.
        air_divisor: cm3 per kilogram for the air volumetric weight.

    Raises:
        ValueError: On an unknown unit, an invalid divisor, or a negative
            input value.
    """
    if dim_unit not in DIMENSIONS_TO_METERS:
        raise ValueError(f"unknown dimension unit {dim_unit!r}")
    if weight_unit not in WEIGHTS_TO_KG:
        raise ValueError(f"unknown weight unit {weight_unit!r}")
    if air_divisor not in AIR_DIVISORS:
        raise ValueError(f"air divisor must be one of {AIR_DIVISORS}")

    meter = DIMENSIONS_TO_METERS[dim_unit]
    cm = meter * 100.0  # meters -> centimeters
    to_kg = WEIGHTS_TO_KG[weight_unit]

    total_cbm = 0.0
    gross_kg = 0.0
    vol_kg = 0.0
    tracked = []

    for line in lines:
        qty = max(int(line.qty), 0)
        length = _to_positive(line.length, "length") * cm
        width = _to_positive(line.width, "width") * cm
        height = _to_positive(line.height, "height") * cm
        weight_kg = _to_positive(line.weight, "weight") * to_kg

        volume_cm3 = length * width * height * qty
        cbm = volume_cm3 / 1_000_000.0

        total_cbm += cbm
        gross_kg += weight_kg * qty
        vol_kg += volume_cm3 / air_divisor

        tracked.append(LineSummary(
            qty=qty,
            length=float(line.length),
            width=float(line.width),
            height=float(line.height),
            weight=float(line.weight),
            cbm=cbm,
        ))

    chargeable_air = max(gross_kg, vol_kg)
    lcl_chargeable_cbm = total_cbm
    lcl_gross_tons = gross_kg / 1000.0

    return Result(
        total_cbm=total_cbm,
        gross_weight_kg=gross_kg,
        volumetric_weight_kg=vol_kg,
        chargeable_air_kg=chargeable_air,
        lcl_chargeable_cbm=lcl_chargeable_cbm,
        lcl_gross_tons=lcl_gross_tons,
        dim_unit=dim_unit,
        weight_unit=weight_unit,
        items=tracked,
    )


class LineSummary:
    """Per-line derived values (dimensions kept in the input units)."""

    __slots__ = ("qty", "length", "width", "height", "weight", "cbm")

    def __init__(self, qty, length, width, height, weight, cbm) -> None:
        self.qty = qty
        self.length = length
        self.width = width
        self.height = height
        self.weight = weight
        self.cbm = cbm


def format_summary(result: Result, air_divisor: int) -> str:
    """Build a plain-text, mail-friendly summary of the shipment totals."""
    f3 = "{:,.3f}".format
    f2 = "{:,.2f}".format
    g = "{:g}".format

    def dim(value: float) -> str:
        return f"{g(value)} {result.dim_unit}"

    def line_heading(idx: int, agg: "LineSummary") -> str:
        return (
            f"Line {idx}: {agg.qty} pc x "
            f"{dim(agg.length)} x {dim(agg.width)} x {dim(agg.height)} "
            f"({g(agg.weight)} {result.weight_unit}/unit) -> {f3(agg.cbm)} CBM"
        )

    rows = ["CBM & Volumetric Weight Summary", "=" * 42]
    for idx, agg in enumerate(result.items, start=1):
        if agg.qty:
            rows.append("  " + line_heading(idx, agg))
    rows.append("")
    rows.append(f"Total CBM          : {f3(result.total_cbm)} m3")
    rows.append(f"Gross weight       : {f2(result.gross_weight_kg)} kg")
    rows.append(
        f"Air volumetric wgt : {f2(result.volumetric_weight_kg)} kg "
        f"(/{air_divisor})"
    )
    rows.append(f"Air chargeable wgt : {f2(result.chargeable_air_kg)} kg")
    rows.append(
        f"LCL chargeable     : {f3(result.lcl_chargeable_cbm)} CBM / "
        f"{f2(result.lcl_gross_tons)} ton"
    )
    return "\n".join(rows)