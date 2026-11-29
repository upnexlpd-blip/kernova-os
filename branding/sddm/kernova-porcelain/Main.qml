import QtQuick
import "../kernova-common" as Kernova

Kernova.Greeter {
    theme: "porcelain"
    wallpaper: Qt.resolvedUrl("wallpaper.jpg")
    backend: sddm
    accounts: userModel
    sessions: sessionModel
}
