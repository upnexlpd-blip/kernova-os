import QtQuick
import "../kernova-common" as Kernova

Kernova.Greeter {
    theme: "ohrid-dawn"
    wallpaper: Qt.resolvedUrl("wallpaper.jpg")
    defaultAvatar: Qt.resolvedUrl("avatar.png")
    backend: sddm
    accounts: userModel
    sessions: sessionModel
}
