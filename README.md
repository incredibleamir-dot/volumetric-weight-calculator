# CBM / Volumetric Weight Calculator

A small desktop tool for freight forwarders and shippers that computes
**CBM**, **gross weight**, and **chargeable / volumetric weight** for LCL and
air-freight shipments. Add boxes, pallets and skids as line items, and the
totals update live. Copy the result as a clean plain-text summary for pasting
into emails.

Built with **Python** and a **PySide6 (Qt6)** modern, light-themed GUI.

![CBM Calculator](docs/app_screenshot.png)

---

## What it calculates

For each line item (identical units of the same dimensions):

- **Line CBM** = `length × width × height × quantity` (in m³).

Then, across all lines:

| Metric | Formula |
|--------|---------|
| **Total CBM** | Σ (boxes/units per line × volume) |
| **Gross weight** | Σ (quantity × weight per unit) |
| **Air volumetric weight** | Σ (volume in cm³) ÷ divisor (IATA **6000**, or **5000**) |
| **Air chargeable weight** | max(gross weight, air volumetric weight) |
| **LCL chargeable** | volume (CBM) |
| **LCL gross** | gross weight ÷ 1000 (metric tons) |

> **Air freight rule of thumb:** volumetrics are (L×W×H in cm) ÷ 6000 per
> unit. If that exceeds the actual weight, freight is charged on the
> volumetric weight.

### Worked example

120 boxes, each **50 × 40 × 40 cm**, **15 kg**:

```
per-box volume  = 0.50 × 0.40 × 0.40        = 0.080 m³
Total CBM       = 120 × 0.080                = 9.600 m³
per-box volume  = 50 × 40 × 40              = 80,000 cm³
Air volumetric  = 80,000 × 120 ÷ 6000       = 1,600 kg
Gross weight    = 120 × 15                   = 1,800 kg
Air chargeable  = max(1,800, 1,600)          = 1,800 kg
LCL gross       = 1,800 ÷ 1000               = 1.800 ton
```

---

## Features

- **Multi-line input** — add any number of box / pallet / skid lines.
- **Unit support** — dimensions in `cm`, `m` or `in`; weight in `kg` or `lb`.
- **Selectable air divisor** — `6000` (IATA international) or `5000`
  (domestic / e-commerce).
- **Live totals** — updates as you type.
- **Per-line CBM** — computed automatically in the table.
- **Copy summary** — one click produces a neat email-ready plain-text block.

## Requirements

- Python 3.9+
- PySide6 (Qt6): `pip install PySide6`

## Installation

```bash
pip install -r requirements.txt
```

## Usage

### GUI

```bash
python main.py
# or
python -m cbm_calculator
```

### Library

```python
from cbm_calculator import LineItem, compute, format_summary

shipment = [
    LineItem(qty=120, length=50, width=40, height=40, weight=15),
    LineItem(qty=10, length=120, width=80, height=90, weight=25),
]

result = compute(shipment, dim_unit="cm", weight_unit="kg", air_divisor=6000)

print(result.total_cbm)            # m³
print(result.gross_weight_kg)
print(result.volumetric_weight_kg)
print(result.chargeable_air_kg)

print(format_summary(result, 6000))  # mail-friendly text
```

## API reference

| Function | Description |
|----------|-------------|
| `compute(lines, dim_unit, weight_unit, air_divisor) -> Result` | Totals for a shipment. |
| `format_summary(result, air_divisor) -> str` | Plain-text summary for emailing. |
| `LineItem(qty, length, width, height, weight)` | One line of identical items. |
| `Result` | `total_cbm`, `gross_weight_kg`, `volumetric_weight_kg`, `chargeable_air_kg`, `lcl_chargeable_cbm`, `lcl_gross_tons`. |

## Project layout

```
cbm_calculator/
├── core.py    # all math (no UI dependency)
├── gui.py     # PySide6 window
├── __init__.py
└── __main__.py
tests/
├── test_core.py   # calculation unit tests
└── test_gui.py    # GUI smoke tests (offscreen / headless-safe)
main.py            # convenience entry point
```

## Running the tests

```bash
python -m pytest
```

The GUI tests run on Qt's `offscreen` platform, so they pass without a
display — safe on headless CI.

## License

MIT — see [LICENSE](LICENSE).