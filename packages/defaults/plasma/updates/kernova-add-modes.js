const modesId = "org.kernova.modes";
if (knownWidgetTypes.includes(modesId)) {
    const defaults = ConfigFile("kernova-modesrc");
    if (String(defaults.readEntry("AddToNewPanel", false)) === "true") {
        const bottom = panels().find(panel => panel.location === "bottom");
        if (bottom && !bottom.widgets(modesId).length) bottom.addWidget(modesId);
        defaults.writeEntry("AddToNewPanel", false);
    }
}
