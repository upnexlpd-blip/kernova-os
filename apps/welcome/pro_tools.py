"""Qt controls for activated, per-user Kernova Pro tools."""
from pathlib import Path
import shlex
import subprocess
import sys

from PySide6.QtCore import QProcess, Qt
from PySide6.QtWidgets import (
    QApplication, QComboBox, QDialog, QDialogButtonBox, QFileDialog, QFormLayout,
    QGridLayout, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem,
    QMessageBox, QPlainTextEdit, QPushButton, QTabWidget, QVBoxLayout, QWidget,
)

import pro_actions as actions


def note(text):
    label = QLabel(text)
    label.setTextFormat(Qt.TextFormat.PlainText)
    label.setWordWrap(True)
    return label


def button(layout, title, callback):
    item = QPushButton(title)
    item.clicked.connect(callback)
    layout.addWidget(item)
    return item


def button_grid(layout, choices):
    grid = QGridLayout()
    layout.addLayout(grid)
    for index, (title, callback) in enumerate(choices):
        item = QPushButton(title)
        item.clicked.connect(callback)
        grid.addWidget(item, index // 2, index % 2)


def folder_field(field, choose, on_selected=None):
    row = QHBoxLayout()
    row.addWidget(field, 1)

    def browse():
        selected = QFileDialog.getExistingDirectory(field, choose, field.text() or str(Path.home()))
        if selected:
            field.setText(selected)
            if on_selected is not None:
                on_selected()
    button(row, choose, browse)
    return row


class LauncherDialog(QDialog):
    def __init__(self, owner, kind, entry):
        super().__init__(owner)
        t = owner.t
        self.setWindowTitle(t("Game profile", "Профил за игра") if kind == "game"
                            else t("Project workspace", "Работен простор"))
        form = QFormLayout(self)
        form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
        self.name = QLineEdit(entry.get("name", ""))
        form.addRow(t("Name", "Име"), self.name)
        self.profile = QComboBox()
        self.directory = QLineEdit(entry.get("directory") or str(Path.home()))
        if kind == "game":
            for value, title in zip(actions.PROFILES, [t("Gaming", "Играње"), t("Coding", "Програмирање"),
                                    t("Battery saver", "Штедење батерија"), t("Maximum", "Максимални перформанси")]):
                self.profile.addItem(title, value)
            self.profile.setCurrentIndex(max(0, self.profile.findData(entry.get("profile"))))
            form.addRow(t("Performance profile", "Профил на перформанси"), self.profile)
            explanation = t("Enter the native game executable and its arguments. For Steam, leave this blank and copy the launch options after saving.",
                            "Внесете ја командата и аргументите за играта. За Steam оставете празно и копирајте ги опциите за стартување откако ќе зачувате.")
        else:
            form.addRow(t("Project folder", "Проектна папка"), folder_field(self.directory, t("Browse", "Прегледај")))
            explanation = t("Enter one program per line. Each starts in the project folder. Quote arguments containing spaces.",
                            "Внесете по една програма во секој ред. Секоја почнува во проектната папка. Ставете ги аргументите со празни места во наводници.")
        form.addRow(note(explanation))
        self.commands = QPlainTextEdit("\n".join(shlex.join(a) for a in entry.get("commands", [])))
        self.commands.setMaximumHeight(90)
        self.commands.setPlaceholderText("supertuxkart" if kind == "game" else "dolphin .\nkonsole --workdir .")
        form.addRow(t("Command", "Команда") if kind == "game" else t("Tools", "Алатки"), self.commands)
        self.error = note("")
        form.addRow(self.error)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)


class ProToolsWidget(QWidget):
    def __init__(self, parent=None, language="en"):
        super().__init__(parent)
        self.language = language
        self.job = None
        self.lists = {}
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.tabs = QTabWidget()
        self.tabs.setUsesScrollButtons(True)
        self.tabs.setElideMode(Qt.TextElideMode.ElideRight)
        layout.addWidget(self.tabs)
        self.message = note("")
        self.message.setAccessibleName(self.t("Pro tool status", "Статус на Pro алатки"))
        layout.addWidget(self.message)
        self.launcher_page("game")
        self.launcher_page("workspace")
        self.backup_page()

    def t(self, english, macedonian):
        return macedonian if self.language.startswith("mk") else english

    def attempt(self, callback):
        from pro_license import is_active
        if not is_active():
            self.message.setText(self.t("Activate Pro in Welcome first.", "Прво активирајте Pro во Welcome."))
            return
        try:
            callback()
        except (OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
            self.message.setText(getattr(exc, "stderr", "") or str(exc))

    def launcher_page(self, kind):
        t = self.t
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.addWidget(note(
            t("A saved native game appears in your application menu. For Steam, copy its launch options into that game’s Properties.",
              "Зачуваната игра ќе се појави во менито. За Steam копирајте ги опциите за стартување во својствата на играта.")
            if kind == "game" else t("Save a folder and the tools you use there. Open the workspace from this list or your application menu.",
                                    "Зачувајте папка и алатки. Отворете го просторот од оваа листа или од менито со апликации.")))
        listing = QListWidget()
        listing.setMaximumHeight(130)
        self.lists[kind] = listing
        layout.addWidget(listing)
        button_grid(layout, [
            (t("Add", "Додај"), lambda: self.attempt(lambda: self.edit(kind))),
            (t("Edit", "Уреди"), lambda: self.attempt(lambda: self.edit(kind, self.selected(kind)))),
            (t("Remove", "Отстрани"), lambda: self.attempt(lambda: self.remove(kind))),
            (t("Launch", "Отвори"), lambda: self.attempt(lambda: self.start_entry(kind))),
        ])
        if kind == "game":
            button(layout, t("Copy options", "Копирај опции"),
                   lambda: self.attempt(self.copy_steam))
        self.tabs.addTab(page, t("Game profiles", "Игри") if kind == "game" else t("Workspaces", "Проекти"))
        self.refresh_entries(kind)

    def refresh_entries(self, kind, selected=None):
        listing = self.lists[kind]
        listing.clear()
        for key, entry in actions.entries(kind):
            item = QListWidgetItem(entry["name"])
            item.setData(Qt.ItemDataRole.UserRole, key)
            listing.addItem(item)
            if key == selected:
                listing.setCurrentItem(item)
        if listing.currentRow() < 0 and listing.count():
            listing.setCurrentRow(0)

    def selected(self, kind):
        item = self.lists[kind].currentItem()
        if not item:
            raise ValueError(self.t("Select a launcher first.", "Прво изберете стартувач."))
        return item.data(Qt.ItemDataRole.UserRole)

    def edit(self, kind, key=None):
        dialog = LauncherDialog(self, kind, actions.load_entry(key) if key else {})
        while dialog.exec() == QDialog.DialogCode.Accepted:
            try:
                key = actions.save_entry(kind, dialog.name.text(), dialog.commands.toPlainText(),
                                         profile=dialog.profile.currentData(), directory=dialog.directory.text(), key=key)
            except (OSError, ValueError) as exc:
                dialog.error.setText(str(exc))
                continue
            self.refresh_entries(kind, key)
            self.message.setText(self.t("Launcher saved.", "Стартувачот е зачуван."))
            return

    def remove(self, kind):
        key = self.selected(kind)
        question = self.t("Remove this saved launcher?", "Да се отстрани овој стартувач?")
        if QMessageBox.question(self, self.windowTitle(), question) == QMessageBox.StandardButton.Yes:
            actions.remove_entry(key)
            self.refresh_entries(kind)

    def start_entry(self, kind):
        key = self.selected(kind)
        if kind == "workspace":
            actions.launch(key)
        else:
            if not actions.load_entry(key)["commands"]:
                raise ValueError(self.t("Use the saved launch options in Steam.", "Користете ги зачуваните опции во Steam."))
            started, _ = QProcess.startDetached(sys.executable, [str(Path(actions.__file__).resolve()), "launch", key])
            if not started:
                raise OSError(self.t("Could not start the game launcher.", "Стартувачот за играта не се отвори."))
        self.message.setText(self.t("Launcher started.", "Стартувачот е отворен."))

    def copy_steam(self):
        QApplication.clipboard().setText(actions.steam_options(self.selected("game")))
        self.message.setText(self.t("Paste into Steam → Properties → Launch Options.",
                                    "Вметнете во Steam → Properties → Launch Options."))

    def backup_page(self):
        t = self.t
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.addWidget(note(t(
            "Each backup copies regular files from one home folder to a separate destination. Symbolic links, devices and the home cache are skipped. Choose a mounted external drive to back up your whole home.",
            "Секоја копија ги зачувува обичните датотеки од домашна папка на посебна локација. Симболички врски, уреди и домашниот кеш се прескокнуваат. За целиот домашен директориум изберете монтиран надворешен диск.")))
        settings = actions.backup_settings()
        self.source = QLineEdit(settings.get("source") or str(Path.home()))
        self.destination = QLineEdit(settings.get("destination") or "")
        self.destination_confirmed = False
        self.destination.textEdited.connect(lambda: self.confirm_backup_destination(False))
        for field, title, on_selected in [
            (self.source, t("Source folder", "Изворна папка"), None),
            (self.destination, t("Backup destination", "Локација на копиите"), self.confirm_backup_destination),
        ]:
            caption = note(title)
            caption.setBuddy(field)
            layout.addWidget(caption)
            layout.addLayout(folder_field(field, t("Browse", "Прегледај"), on_selected))
        button(layout, t("Back up now", "Создај копија"), lambda: self.attempt(self.back_up))
        button(layout, t("Schedule daily", "Закажи дневно"), lambda: self.attempt(lambda: self.set_schedule(True)))
        button(layout, t("Stop schedule", "Запри распоред"), lambda: self.attempt(lambda: self.set_schedule(False)))
        self.schedule_label = note("")
        layout.addWidget(self.schedule_label)
        self.snapshot = QComboBox()
        caption = note(t("Backup date (UTC)", "Датум на копија (UTC)"))
        caption.setBuddy(self.snapshot)
        layout.addWidget(caption)
        layout.addWidget(self.snapshot)
        button(layout, t("Refresh dates", "Освежи датуми"), lambda: self.attempt(self.refresh_dates))
        button(layout, t("Restore a copy", "Врати копија"), lambda: self.attempt(self.restore))
        self.tabs.addTab(page, t("Backups", "Копии"))
        self.update_schedule()
        if self.destination.text():
            try:
                self.refresh_dates()
            except (OSError, ValueError) as exc:
                self.message.setText(str(exc))

    def update_schedule(self):
        try:
            state = subprocess.run(["systemctl", "--user", "is-enabled", actions.TIMER],
                                   capture_output=True, text=True, timeout=3)
            active = state.stdout.strip() == "enabled"
        except (OSError, subprocess.SubprocessError):
            active = False
        self.schedule_label.setText(
            self.t("Daily backups enabled. Missed runs catch up at your next user session.",
                   "Дневните копии се вклучени. Пропуштена копија се создава при следната сесија.")
            if active else self.t("Daily backups off.", "Дневните копии се исклучени."))

    def set_schedule(self, enabled):
        if enabled:
            self.save_backup_destination()
        actions.schedule(enabled)
        self.update_schedule()

    def confirm_backup_destination(self, confirmed=True):
        self.destination_confirmed = confirmed

    def save_backup_destination(self):
        confirmed = self.destination_confirmed
        self.destination_confirmed = False
        actions.save_backup_paths(self.source.text(), self.destination.text(), confirm_destination=confirmed)

    def refresh_dates(self):
        keys = actions.snapshots(self.destination.text())
        self.snapshot.clear()
        for key in keys:
            self.snapshot.addItem(key[:10] + " " + key[11:19].replace("-", ":"), key)

    def back_up(self):
        if self.job:
            raise ValueError(self.t("A backup operation is running.", "Во тек е операција за копирање."))
        self.save_backup_destination()
        self.start_job(["backup"])

    def restore(self):
        key = self.snapshot.currentData()
        if not key:
            raise ValueError(self.t("Select a backup date first.", "Прво изберете датум на копија."))
        parent = QFileDialog.getExistingDirectory(self, self.t("Choose a folder for the restored copy",
                                                                "Изберете место за обновената копија"))
        if parent:
            self.start_job(["restore", self.destination.text(), key, parent])

    def start_job(self, args):
        if self.job:
            raise ValueError(self.t("A backup operation is running.", "Во тек е операција за копирање."))
        job = QProcess(self)
        self.job = job
        job.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)

        def finished(code, _status):
            output = bytes(job.readAllStandardOutput()).decode(errors="replace").strip()
            self.job = None
            job.deleteLater()
            self.message.setText(output)
            if code == 0 and args[0] == "backup":
                self.attempt(self.refresh_dates)

        job.finished.connect(finished)
        job.start(sys.executable, [str(Path(actions.__file__).resolve()), *args])
        if not job.waitForStarted(2000):
            self.job = None
            job.deleteLater()
            raise OSError(job.errorString())
        self.message.setText(self.t("Copying files…", "Се копираат датотеки…"))
