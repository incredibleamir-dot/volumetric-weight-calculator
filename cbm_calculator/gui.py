"""PySide6 (Qt6) front end for the CBM / volumetric-weight calculator.

A modern light-themed, single-window app with a table of line items
(boxes / pallets / skids), global unit selectors, a live totals panel and a
one-click copy action that produces a mail-friendly plain-text summary.
"""

from __future__ import annotations

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QFrame,
    QGraphicsDropShadowEffect,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMainWindow,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from .core import AIR_DIVISORS, LineItem, compute, format_summary

# ---------------------------------------------------------------------------
# Theme
# ---------------------------------------------------------------------------

BG = "#F3F5F9"
CARD = "#FFFFFF"
BORDER = "#E7EAF1"
TEXT = "#0F172A"
MUTED = "#64748B"
ACCENT = "#1D4ED8"
SUCCESS = "#16A34A"
GRID = "#EEF0F5"

FONT_FAMILY = "Segoe UI"

APP_STYLESHEET = f"""
    QWidget {{
        background-color: {BG};
        color: {TEXT};
        font-family: "{FONT_FAMILY}";
        font-size: 14px;
    }}
    QFrame#Card {{ background-color: {CARD}; border: 1px solid {BORDER};
        border-radius: 14px; }}
    QLabel#Caption {{ color: {MUTED}; font-size: 11px; font-weight: 700;
        letter-spacing: 1px; }}
    QLabel#Title {{ font-size: 22px; font-weight: 700; }}
    QLabel#Subtitle {{ color: {MUTED}; font-size: 12px; }}
    QLabel#Metric {{ font-size: 20px; font-weight: 700;
        background-color: #F8FAFC; border: 1px solid {GRID};
        border-radius: 10px; padding: 8px 12px; }}
    QLabel#MetricValue {{ font-size: 20px; font-weight: 700; color: {ACCENT}; }}
    QComboBox {{
        background-color: {CARD}; border: 1px solid {BORDER};
        border-radius: 8px; padding: 4px 26px 4px 10px; }}
    QComboBox:focus {{ border: 1px solid {ACCENT}; }}
    QComboBox::drop-down {{ border: none; width: 0px; }}
    QComboBox::down-arrow {{ image: none; border: none; }}
    QPushButton#Primary {{
        background-color: {ACCENT}; color: #FFFFFF; border: none;
        border-radius: 8px; padding: 8px 16px; font-weight: 600; }}
    QPushButton#Primary:hover {{ background-color: #1E40AF; }}
    QPushButton#Ghost {{
        background-color: #EEF2FF; color: {ACCENT}; border: 1px solid #C7D2FE;
        border-radius: 8px; padding: 8px 16px; font-weight: 600; }}
    QPushButton#Danger {{
        background-color: #FEE2E2; color: #B91C1C;
        border: 1px solid #FECACA; border-radius: 8px;
        padding: 8px 16px; font-weight: 600; }}
    QTableWidget {{
        background-color: {CARD}; alternate-background-color: #FAFBFF;
        border: 1px solid {GRID}; border-radius: 10px;
        gridline-color: {GRID}; }}
    QHeaderView::section {{
        background-color: #F1F5F9; color: {MUTED};
        border: none; padding: 6px; font-weight: 700; }}
    QTableWidget::item {{ padding: 4px; }}
    QStatusBar {{ background: transparent; }}
"""


class ComboBox(QComboBox):
    """A drop-down with a custom paint-drawn chevron instead of the native
    arrow (the native arrow is disabled via stylesheet)."""

    def paintEvent(self, event):  # noqa: N802 (Qt naming)
        super().paintEvent(event)

        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        pen = QPen(QColor(ACCENT))
        pen.setWidthF(1.6)
        pen.setCapStyle(Qt.RoundCap)
        pen.setJoinStyle(Qt.RoundJoin)
        painter.setPen(pen)

        size = 5
        cx = self.rect().right() - 16
        cy = self.rect().center().y()
        point_top = QPointF(cx - size, cy - 2.5)
        point_mid = QPointF(cx, cy + 2.5)
        point_bottom = QPointF(cx + size, cy - 2.5)
        painter.drawPolyline([point_top, point_mid, point_bottom])
        painter.end()


class CbmWindow(QMainWindow):
    """Main application window."""

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("CBM / Volumetric Weight Calculator")
        self.resize(860, 640)
        self.setStyleSheet(APP_STYLESHEET)

        self._build_ui()
        self._add_default_rows()
        self._recompute()

    # -- UI ----------------------------------------------------------------
    def _build_ui(self) -> None:
        central = QWidget()
        outer = QVBoxLayout(central)
        outer.setContentsMargins(28, 24, 28, 24)
        outer.setSpacing(14)
        self.setCentralWidget(central)

        # Header ----------------------------------------------------------
        self.title = QLabel("CBM / Volumetric Weight Calculator")
        self.title.setObjectName("Title")
        outer.addWidget(self.title)

        self.subtitle = QLabel(
            "Add boxes, pallets and skids as line items. Totals update live."
        )
        self.subtitle.setObjectName("Subtitle")
        outer.addWidget(self.subtitle)

        # Units -----------------------------------------------------------
        units = QHBoxLayout()
        self.dim_unit = ComboBox()
        self.dim_unit.addItems(["cm", "m", "in"])
        self.weight_unit = ComboBox()
        self.weight_unit.addItems(["kg", "lb"])
        self.air_divisor = ComboBox()
        self.air_divisor.addItems([str(d) for d in AIR_DIVISORS])

        for w, label in (
            (self.dim_unit, "Dimensions"),
            (self.weight_unit, "Weight"),
            (self.air_divisor, "Air ÷ (cm3/kg)"),
        ):
            cap = QLabel(label)
            cap.setObjectName("Caption")
            units.addWidget(cap)
            units.addWidget(w)
            units.addSpacing(12)
        units.addStretch(1)
        outer.addLayout(units)

        # Items table -----------------------------------------------------
        table_card = QFrame()
        table_card.setObjectName("Card")
        self._add_shadow(table_card)
        table_layout = QVBoxLayout(table_card)
        table_layout.setContentsMargins(16, 16, 16, 16)
        table_layout.setSpacing(10)

        header = QHBoxLayout()
        cap = QLabel("LINE ITEMS")
        cap.setObjectName("Caption")
        header.addWidget(cap)
        header.addStretch(1)
        add_btn = QPushButton("+ Add line")
        add_btn.setObjectName("Primary")
        add_btn.setCursor(Qt.PointingHandCursor)
        add_btn.clicked.connect(self._add_row)
        header.addWidget(add_btn)
        remove_btn = QPushButton("Remove selected")
        remove_btn.setObjectName("Ghost")
        remove_btn.setCursor(Qt.PointingHandCursor)
        remove_btn.clicked.connect(self._remove_selected)
        header.addWidget(remove_btn)
        clear_btn = QPushButton("Clear all")
        clear_btn.setObjectName("Danger")
        clear_btn.setCursor(Qt.PointingHandCursor)
        clear_btn.clicked.connect(self._clear_all)
        header.addWidget(clear_btn)
        table_layout.addLayout(header)

        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(
            ["Qty", "Length", "Width", "Height", "Weight", "Line CBM"]
        )
        self.table.verticalHeader().setVisible(False)
        self.table.setAlternatingRowColors(True)
        self.table.horizontalHeader().setSectionResizeMode(
            5, QHeaderView.ResizeToContents
        )
        self.table.horizontalHeader().setSectionResizeMode(
            QHeaderView.Stretch
        )
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(5, QHeaderView.ResizeToContents)
        for col in range(4):
            header.setSectionResizeMode(col, QHeaderView.Stretch)
        header.setSectionResizeMode(4, QHeaderView.Stretch)

        self.table.itemChanged.connect(self._on_item_changed)
        table_layout.addWidget(self.table)
        outer.addWidget(table_card, stretch=2)

        # Totals card -------------------------------------------------------
        totals = QFrame()
        totals.setObjectName("Card")
        self._add_shadow(totals)
        tots = QGridLayout(totals)
        tots.setContentsMargins(18, 16, 18, 16)
        tots.setHorizontalSpacing(18)
        tots.setVerticalSpacing(10)

        self.total_cbm_lbl = self._metric(tots, 0, 0, "Total CBM (m3)")
        self.gross_lbl = self._metric(tots, 0, 1, "Gross weight (kg)")
        self.vol_lbl = self._metric(tots, 0, 2, "Air volumetric (kg)")
        self.charge_lbl = self._metric(tots, 0, 3, "Air chargeable (kg)")
        self.lcl_lbl = self._metric(tots, 1, 0, "LCL chargeable (CBM)")
        self.tons_lbl = self._metric(tots, 1, 1, "LCL gross (ton)")
        tots.setColumnStretch(4, 1)
        outer.addWidget(totals)

        # Copy --------------------------------------------------------------
        self.copy_btn = QPushButton("Copy summary for email")
        self.copy_btn.setObjectName("Primary")
        self.copy_btn.setCursor(Qt.PointingHandCursor)
        self.copy_btn.setMinimumHeight(44)
        self.copy_btn.clicked.connect(self._copy_summary)
        outer.addWidget(self.copy_btn, alignment=Qt.AlignRight)

    def _metric(self, grid, row, col, caption) -> QLabel:
        box = QVBoxLayout()
        cap = QLabel(caption)
        cap.setObjectName("Caption")
        val = QLabel("—")
        val.setObjectName("MetricValue")
        box.addWidget(cap)
        box.addWidget(val)
        grid.addLayout(box, row, col)
        return val

    def _add_shadow(self, widget: QWidget) -> None:
        effect = QGraphicsDropShadowEffect(widget)
        effect.setBlurRadius(24)
        effect.setOffset(0, 4)
        effect.setColor(QColor(15, 23, 42, 28))
        widget.setGraphicsEffect(effect)

    # -- Table behaviour ----------------------------------------------------
    def _new_row(self, qty="120", length="50", width="40", height="40",
                 weight="15") -> None:
        row = self.table.rowCount()
        self.table.insertRow(row)
        self.table.blockSignals(True)
        values = [qty, length, width, height, weight]
        for col, value in enumerate(values):
            item = QTableWidgetItem(str(value))
            item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.table.setItem(row, col, item)
        cbm_item = QTableWidgetItem("—")
        cbm_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
        cbm_item.setFlags(Qt.ItemIsEnabled)
        self.table.setItem(row, 5, cbm_item)
        self.table.blockSignals(False)
        self.table.selectRow(row)

    def _add_default_rows(self) -> None:
        self._new_row()  # sample boxes

    def _add_row(self) -> None:
        self._new_row()

    def _remove_selected(self) -> None:
        rows = sorted({i.row() for i in self.table.selectedIndexes()},
                      reverse=True)
        if not rows and self.table.rowCount():
            rows = [self.table.currentRow()]
        for row in rows:
            if 0 <= row < self.table.rowCount():
                self.table.removeRow(row)
        self._recompute()

    def _clear_all(self) -> None:
        self.table.blockSignals(True)
        self.table.setRowCount(0)
        self.table.blockSignals(False)
        self._recompute()

    def _on_item_changed(self, _item) -> None:
        self._recompute()

    # -- Computation ---------------------------------------------------------
    def _lines(self) -> list:
        lines = []
        for r in range(self.table.rowCount()):
            def val(col):
                item = self.table.item(r, col)
                if item is None:
                    return 0
                text = str(item.text()).strip()
                return float(text) if text else 0.0
            lines.append(LineItem(
                qty=int(val(0)),
                length=val(1),
                width=val(2),
                height=val(3),
                weight=val(4),
            ))
        return lines

    def _recompute(self) -> None:
        try:
            result = compute(
                self._lines(),
                dim_unit=self.dim_unit.currentText(),
                weight_unit=self.weight_unit.currentText(),
                air_divisor=int(self.air_divisor.currentText()),
            )
        except ValueError:
            return

        f3 = "{:,.3f}".format
        f2 = "{:,.2f}".format
        self.total_cbm_lbl.setText(f2(result.total_cbm))
        self.gross_lbl.setText(f2(result.gross_weight_kg))
        self.vol_lbl.setText(f2(result.volumetric_weight_kg))
        self.charge_lbl.setText(f2(result.chargeable_air_kg))
        self.lcl_lbl.setText(f2(result.lcl_chargeable_cbm))
        self.tons_lbl.setText(f2(result.lcl_gross_tons))

        self.table.blockSignals(True)
        for r, agg in enumerate(result.items):
            item = self.table.item(r, 5)
            if item is not None:
                item.setText(f2(agg.cbm))
        self.table.blockSignals(False)

    def _copy_summary(self) -> None:
        try:
            result = compute(
                self._lines(),
                dim_unit=self.dim_unit.currentText(),
                weight_unit=self.weight_unit.currentText(),
                air_divisor=int(self.air_divisor.currentText()),
            )
        except ValueError:
            return
        text = format_summary(result, int(self.air_divisor.currentText()))
        QApplication.clipboard().setText(text)
        self.statusBar().showMessage(
            "Summary copied to clipboard.", 4000
        )


def run() -> int:
    """Create the Qt application and show the main window."""
    QApplication.setOrganizationName("cbm-calculator")
    QApplication.setApplicationName("CBM / Volumetric Weight Calculator")

    app = QApplication([])
    app.setFont(QFont(FONT_FAMILY, 10))
    window = CbmWindow()
    window.show()
    return app.exec()