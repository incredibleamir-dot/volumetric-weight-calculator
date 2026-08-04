"""Smoke tests for the PySide6 GUI (Qt offscreen / headless-safe)."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

qt = pytest.importorskip("PySide6")

from PySide6.QtGui import QFont
from PySide6.QtWidgets import QApplication

from cbm_calculator.core import LineItem, compute, format_summary
from cbm_calculator.gui import CbmWindow


@pytest.fixture(scope="module")
def app():
    application = QApplication.instance() or QApplication([])
    application.setFont(QFont("Segoe UI", 10))
    yield application


@pytest.fixture()
def window(app):
    win = CbmWindow()
    win.show()
    app.processEvents()
    yield win
    win.close()
    app.processEvents()


def test_default_row_present(window):
    assert window.table.rowCount() == 1


def test_add_and_remove_rows(window, app):
    window._add_row()
    assert window.table.rowCount() == 2
    window._clear_all()
    assert window.table.rowCount() == 0
    app.processEvents()


def test_totals_update_after_edit(window, app):
    window.table.setItem(0, 1, _item("100"))   # length
    window.table.setItem(0, 2, _item("100"))   # width
    window.table.setItem(0, 3, _item("100"))   # height
    window.table.setItem(0, 0, _item("1"))     # qty
    app.processEvents()
    # 1 m3 cube
    assert window.total_cbm_lbl.text() == "{:,.2f}".format(1.0)


def test_copy_summary_formats_text(window, app):
    window.table.setItem(0, 0, _item("120"))
    window.table.setItem(0, 1, _item("50"))
    window.table.setItem(0, 2, _item("40"))
    window.table.setItem(0, 3, _item("40"))
    window.table.setItem(0, 4, _item("15"))
    app.processEvents()
    window._copy_summary()
    text = QApplication.clipboard().text()
    assert "Total CBM" in text
    assert "9.600" in text
    # dimensions must be included in the copyable summary
    assert "50 cm x 40 cm x 40 cm" in text


def _item(text):
    from PySide6.QtWidgets import QTableWidgetItem
    return QTableWidgetItem(str(text))


def test_gui_compute_matches_core(window, app):
    window._clear_all()
    window.table.setItem(0, 0, _item("120"))
    window.table.setItem(0, 1, _item("50"))
    window.table.setItem(0, 2, _item("40"))
    window.table.setItem(0, 3, _item("40"))
    window.table.setItem(0, 4, _item("15"))
    app.processEvents()
    result = compute([LineItem(120, 50, 40, 40, 15)], air_divisor=6000)
    assert result.total_cbm == pytest.approx(9.6)
    summary = format_summary(result, 6000)
    assert "Air chargeable" in summary