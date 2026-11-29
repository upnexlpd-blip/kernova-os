"""Native Plasma dialogs for collecting and reviewing a setup."""
from copy import deepcopy
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFileDialog, QFormLayout,
                               QHBoxLayout, QInputDialog, QLabel, QLineEdit, QListWidget, QListWidgetItem,
                               QMessageBox, QPushButton, QVBoxLayout, QWidget)

from desktop import current_theme

ROLES = ("app", "editor", "terminal", "folder")


def pick_app(apps, role, prompt):
    options = sorted(((info.get_display_name() + "  (" + key + ")", key) for key, info in apps.apps.items()
                      if role not in ("editor", "terminal") or apps.role(key) == role), key=lambda x: x[0].casefold())
    if not options:
        QMessageBox.information(None, "KERNOVA Modes", "No compatible installed application was found.")
        return None
    default = next((i for i, (_, key) in enumerate(options) if key == "org.kde.kate" and role == "editor"), 0)
    label, ok = QInputDialog.getItem(None, "KERNOVA Modes", prompt, [o[0] for o in options], default, False)
    return dict(options)[label] if ok else None


def choose_folder(initial, title):
    return QFileDialog.getExistingDirectory(None, title, initial or str(Path.home()))


def preview(mode):
    theme = mode["theme"]
    lines = [mode["name"], f"Global theme: {theme['global']}", f"Color scheme: {theme['colors']}",
             "Project folder: " + (mode["folder"] or "(none)"), "", "Applications:"]
    for spec in mode["apps"]:
        line = f"• {spec['app']} ({spec['role']})"
        p = spec["place"]
        if p:
            line += f" — workspace {p['workspace']}, {p['monitor']}, {p['width']} × {p['height']} at {p['x']}, {p['y']}"
        lines.append(line)
    return "\n".join(lines)


def edit(apps, bridge, previous=None, reserved=()):
    windows = apps.windows(bridge)
    previous = previous or {}
    dialog = QDialog()
    dialog.setWindowTitle("Edit mode" if previous else "Save current setup as mode")
    layout = QVBoxLayout(dialog)
    form = QFormLayout()
    name = QLineEdit(previous.get("name", ""))
    form.addRow("Mode name", name)
    folder = QLineEdit(previous.get("folder", ""))
    browse = QPushButton("Browse…")
    def browse_folder():
        chosen = choose_folder(folder.text(), "Choose project folder")
        if chosen:
            folder.setText(chosen)
    browse.clicked.connect(browse_folder)
    row = QHBoxLayout()
    row.addWidget(folder)
    row.addWidget(browse)
    form.addRow("Project folder", row)
    theme = previous.get("theme") or current_theme()
    theme_label = QLabel(theme["global"] + " / " + theme["colors"])
    form.addRow("Saved appearance", theme_label)
    layout.addLayout(form)
    capture = QCheckBox("Replace with current appearance")
    if previous:
        layout.addWidget(capture)
    layout.addWidget(QLabel("Select windows and how each application should open."))
    if not bridge.available:
        layout.addWidget(QLabel("Window placement is unavailable in this session."))
    items = QListWidget()
    layout.addWidget(items)
    rows = []
    def add(spec, title, checked):
        item = QListWidgetItem(items)
        widget = QWidget()
        box = QHBoxLayout(widget)
        box.setContentsMargins(4, 0, 4, 0)
        box.addWidget(check := QCheckBox(title))
        check.setChecked(checked)
        box.addStretch()
        box.addWidget(combo := QComboBox())
        combo.addItems(ROLES)
        combo.setCurrentText(spec["role"])
        item.setSizeHint(widget.sizeHint())
        items.setItemWidget(item, widget)
        rows.append((check, combo, spec))
    for spec in previous.get("apps", []):
        add(deepcopy(spec), spec["app"] + " (saved)", True)
    for w in windows:
        key = w["app"]
        if key in apps.apps:
            add({"app": key, "role": apps.role(key), "place": w["place"]},
                apps.apps[key].get_display_name() + (" — " + w["title"] if w["title"] else ""), False)
    review = QPushButton("Review setup…")
    buttons = QDialogButtonBox(QDialogButtonBox.Cancel)
    buttons.addButton(review, QDialogButtonBox.AcceptRole)
    layout.addWidget(buttons)
    answer = None
    def verify():
        nonlocal answer
        label, directory = name.text().strip(), folder.text().strip()
        if not label or label.casefold() in reserved:
            QMessageBox.information(dialog, "Mode name", "Choose a unique mode name.")
            return
        if directory:
            path = Path(directory).expanduser()
            if not path.is_absolute() or not path.is_dir():
                QMessageBox.information(dialog, "Project folder", "Choose an existing absolute folder.")
                return
            directory = str(path.resolve())
        selected = [dict(spec, role=combo.currentText()) for check, combo, spec in rows if check.isChecked()]
        for spec in selected:
            if spec["role"] in ("editor", "terminal") and apps.role(spec["app"]) != spec["role"] and spec["app"] in apps.apps:
                QMessageBox.information(dialog, "Application role", f"{spec['app']} has no supported {spec['role']} launcher.")
                return
        if not directory and any(s["role"] in ("editor", "terminal", "folder") for s in selected):
            QMessageBox.information(dialog, "Project folder", "Choose the folder for these applications.")
            return
        candidate = {"name": label, "folder": directory, "apps": selected,
                     "theme": current_theme() if capture.isChecked() else theme}
        box = QMessageBox(QMessageBox.Question, "Save this setup?", preview(candidate),
                          QMessageBox.Save | QMessageBox.Cancel, dialog)
        box.setTextFormat(Qt.PlainText)
        if box.exec() == QMessageBox.Save:
            answer = candidate
            dialog.accept()
    review.clicked.connect(verify)
    buttons.rejected.connect(dialog.reject)
    dialog.resize(650, 440)
    dialog.exec()
    return answer


def manage(store, apps, bridge, presets):
    dialog = QDialog()
    dialog.setWindowTitle("Manage modes")
    layout = QVBoxLayout(dialog)
    items = QListWidget()
    layout.addWidget(items)
    custom = store.data["custom"]
    def reload():
        items.clear()
        for key, mode in custom.items():
            item = QListWidgetItem(mode["name"], items)
            item.setData(Qt.UserRole, key)
        items.setCurrentRow(0)
    def change(remove):
        if not items.currentItem():
            return
        key = items.currentItem().data(Qt.UserRole)
        if remove:
            if QMessageBox.question(dialog, "Delete mode", "Delete " + custom[key]["name"] + "?",
                                    QMessageBox.Yes | QMessageBox.Cancel, QMessageBox.Cancel) != QMessageBox.Yes:
                return
            del custom[key]
        else:
            reserved = {s.casefold() for s in presets} | {m["name"].casefold() for k, m in custom.items() if k != key}
            result = edit(apps, bridge, custom[key], reserved)
            if not result:
                return
            custom[key] = result
        store.save()
        reload()
    reload()
    row = QHBoxLayout()
    for title, func in [("Edit / Rename…", lambda: change(False)), ("Delete…", lambda: change(True)), ("Close", dialog.accept)]:
        button = QPushButton(title)
        button.clicked.connect(func)
        row.addWidget(button)
    layout.addLayout(row)
    dialog.exec()
