import QtQuick

Row {
    id: status

    required property color ink
    property var preview
    readonly property string network: preview ? preview.network : networkSource.item?.symbol || ""
    readonly property real networkLevel: preview ? 1 : networkSource.item?.level || 0
    readonly property real battery: preview ? preview.battery : batterySource.item?.charge ?? -1

    spacing: 14

    Loader {
        id: networkSource
        active: !status.preview && Qt.platform.os === "linux"
        source: "NetworkStatus.qml"
        visible: false
    }

    Loader {
        id: batterySource
        active: !status.preview && Qt.platform.os === "linux"
        source: "BatteryStatus.qml"
        visible: false
    }

    GreeterIcon {
        visible: status.network !== ""
        width: 42
        height: 39
        symbol: status.network
        level: status.networkLevel
        ink: status.ink
        Accessible.role: Accessible.Graphic
        Accessible.name: symbol === "wifi" ? qsTr("Wi-Fi signal") : qsTr("Wired network")
    }

    GreeterIcon {
        visible: status.battery >= 0
        width: 49
        height: 39
        symbol: "battery"
        level: Math.max(0, Math.min(1, status.battery))
        ink: status.ink
        Accessible.role: Accessible.Graphic
        Accessible.name: qsTr("Battery %1%").arg(Math.round(status.battery * 100))
    }
}
