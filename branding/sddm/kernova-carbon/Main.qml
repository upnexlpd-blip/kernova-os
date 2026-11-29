import QtQuick
import "../kernova-common" as Kernova

Kernova.Greeter {
    theme: "carbon"
    wallpaper: Qt.resolvedUrl("wallpaper.jpg")
    backend: sddm
    accounts: userModel
    sessions: sessionModel
}
