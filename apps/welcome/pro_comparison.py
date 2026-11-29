"""Edition comparison, checkout and activation inside KERNOVA Welcome."""

from pathlib import Path

from PySide6.QtCore import QObject, QRunnable, Qt, QThreadPool, QUrl, Signal, Slot
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (QFrame, QGridLayout, QLabel, QLineEdit, QMessageBox,
                               QPushButton, QSizePolicy, QVBoxLayout, QWidget)

import pro_license
from system_info import language_for


TITLE = "Kernova 2.0 Pro"
BUY_URL = "https://kernova-os.com/pro#buy-pro"

# Apply the Pro palette only while its page is open.
WINDOW_STYLE = """
    QWidget#kernovaWelcome, QScrollArea#proScroll, QWidget#proPage {
        background-color: #192231; color: #f1f4ff;
    }
    QWidget#kernovaWelcome QLabel, QWidget#kernovaWelcome QCheckBox { color: #f1f4ff; }
    QWidget#kernovaWelcome QListWidget {
        background: #141d2c; color: #f1f4ff; border: 1px solid #99acdf;
        border-radius: 5px; padding: 3px;
    }
    QWidget#kernovaWelcome QListWidget::item { padding: 5px 2px; }
    QWidget#kernovaWelcome QListWidget::item:selected { background: #afc1ff; color: #111b2b; }
    QWidget#kernovaWelcome QPushButton { background: #29374a; color: #f1f4ff;
        border: 1px solid #68778c; border-radius: 4px; padding: 5px 14px; }
    QWidget#kernovaWelcome QPushButton:focus { border-color: #b2c5ff; }
"""


def build_header(layout):
    hero = QFrame()
    hero.setObjectName("proHero")
    artwork = Path(__file__).with_name("icons") / "pro-ribbon.jpg"
    hero.setStyleSheet(
        f'QFrame#proHero {{ background: #131d31; border-image: url("{artwork.as_posix()}") 0 stretch stretch; }}'
    )
    header = QVBoxLayout(hero)
    header.setContentsMargins(16, 24, 12, 19)
    header.setSpacing(4)
    title = QLabel(TITLE)
    title.setWordWrap(True)
    font = title.font()
    font.setBold(True)
    font.setPointSizeF(max(18, font.pointSizeF() * 2.2))
    title.setFont(font)
    title.setStyleSheet("color: #ffffff; background: transparent;")
    header.addWidget(title)
    layout.addWidget(hero)


def build_comparison(layout, t):
    rows = (
        (t("pro_feature"), "Kernova OS", TITLE),
        (t("pro_gaming"), t("pro_gaming_free"), t("pro_gaming_paid")),
        (t("pro_projects"), t("pro_projects_free"), t("pro_projects_paid")),
        (t("pro_backups"), t("pro_backups_free"), t("pro_backups_paid")),
        (t("pro_price"), t("pro_free"), t("pro_price_once")),
    )
    table = QFrame()
    table.setAccessibleName(t("pro_comparison"))
    table.setStyleSheet("QFrame#proTable { background: #566378; border: 1px solid #758196; }")
    table.setObjectName("proTable")
    grid = QGridLayout(table)
    grid.setContentsMargins(1, 1, 1, 1)
    grid.setSpacing(1)
    for column, stretch in enumerate((23, 37, 40)):
        grid.setColumnStretch(column, stretch)
    for row, values in enumerate(rows):
        for column, value in enumerate(values):
            cell = QLabel(value)
            cell.setTextFormat(Qt.TextFormat.PlainText)
            cell.setWordWrap(True)
            policy = cell.sizePolicy()
            policy.setHorizontalPolicy(QSizePolicy.Policy.Ignored)
            cell.setSizePolicy(policy)
            cell.setMargin(8)
            background = "#303d61" if column == 2 else "#1d2839"
            weight = "bold" if row == 0 or column == 0 else "normal"
            cell.setStyleSheet(f"color: #f4f6ff; background: {background}; font-weight: {weight};")
            if row and column:
                cell.setAccessibleName(f"{values[0]}, {rows[0][column]}, {value}")
            grid.addWidget(cell, row, column)
    layout.addWidget(table)


class ActivationSignals(QObject):
    finished = Signal(str)


class Activate(QRunnable):
    def __init__(self, code, signals):
        super().__init__()
        self.code = code
        self.signals = signals

    def run(self):
        try:
            pro_license.activate(self.code)
            result = ""
        except pro_license.LicenseError as exc:
            result = str(exc)
        self.signals.finished.emit(result)


class ProPage(QWidget):
    def __init__(self, t, activation_code=None, parent=None):
        super().__init__(parent)
        self.t = t
        self.body = QVBoxLayout(self)
        self.body.setContentsMargins(0, 0, 0, 0)
        build_header(self.body)
        if pro_license.is_active():
            self.show_tools()
            return

        self.signals = ActivationSignals()
        self.signals.finished.connect(self.activation_finished)
        self.offer = QWidget()
        layout = QVBoxLayout(self.offer)
        layout.setContentsMargins(0, 0, 0, 0)
        self.body.addWidget(self.offer)
        build_comparison(layout, t)
        note = QLabel(t("pro_purchase_note"))
        note.setWordWrap(True)
        layout.addWidget(note)
        buy = QPushButton(t("pro_buy"))
        buy.clicked.connect(self.buy)
        layout.addWidget(buy, alignment=Qt.AlignmentFlag.AlignLeft)

        self.code = QLineEdit()
        self.code.setMaxLength(128)
        self.code.setEchoMode(QLineEdit.EchoMode.Password)
        hint = QLabel(t("pro_activation_hint"))
        hint.setWordWrap(True)
        layout.addWidget(hint)
        code_label = QLabel(t("pro_code"))
        code_label.setWordWrap(True)
        code_label.setBuddy(self.code)
        layout.addWidget(code_label)
        layout.addWidget(self.code)
        self.submit = QPushButton(t("pro_activate"))
        self.submit.clicked.connect(self.redeem)
        self.code.returnPressed.connect(self.redeem)
        layout.addWidget(self.submit, alignment=Qt.AlignmentFlag.AlignLeft)
        self.status = QLabel()
        self.status.setWordWrap(True)
        self.status.setAccessibleName(t("pro_status"))
        layout.addWidget(self.status)
        try:
            pro_license.device_id()
        except pro_license.LicenseError as exc:
            self.status.setText(t(str(exc)))
            self.code.setEnabled(False)
        self.submit.setEnabled(False)
        self.code.textChanged.connect(
            lambda text: self.submit.setEnabled(self.code.isEnabled() and bool(text.strip()))
        )
        if activation_code:
            self.code.setText(activation_code)

    def buy(self):
        if not QDesktopServices.openUrl(QUrl(BUY_URL)):
            QMessageBox.warning(self, TITLE, self.t("pro_buy_failed", url=BUY_URL))

    @Slot()
    def redeem(self):
        if not self.code.isEnabled() or not self.submit.isEnabled():
            return
        self.submit.setEnabled(False)
        self.code.setEnabled(False)
        self.status.setText(self.t("pro_activating"))
        QThreadPool.globalInstance().start(Activate(self.code.text(), self.signals))

    @Slot(str)
    def activation_finished(self, error):
        if error:
            self.status.setText(self.t(error))
            self.code.setEnabled(True)
            self.submit.setEnabled(True)
            self.code.setFocus()
            return
        self.code.clear()
        self.body.removeWidget(self.offer)
        self.offer.hide()
        self.offer.deleteLater()
        self.show_tools()

    def show_tools(self):
        from pro_tools import ProToolsWidget

        active = QLabel(self.t("pro_active"))
        active.setWordWrap(True)
        self.body.addWidget(active)
        self.body.addWidget(ProToolsWidget(language=language_for(self.t.locale.name())))
