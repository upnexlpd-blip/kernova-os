import QtQuick
import "../kernova-common" as Kernova

Kernova.Greeter {
    theme: "aurora-glass"
    wallpaper: Qt.resolvedUrl("wallpaper.jpg")
    glassArtwork: Qt.resolvedUrl("glass.jpg")
    defaultAvatar: Qt.resolvedUrl("avatar.png")
    backend: sddm
    accounts: userModel
    sessions: sessionModel
}
