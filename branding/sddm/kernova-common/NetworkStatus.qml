import QtQuick
import org.kde.plasma.networkmanagement as Network

Item {
    readonly property string connection: indicator.connectionIcon
    readonly property var signalStrength: /^network-wireless-(\d+)$/.exec(connection)
    readonly property string symbol: connection.startsWith("network-wireless-") ? "wifi"
                                     : connection.startsWith("network-wired") ? "wired" : ""
    readonly property real level: signalStrength ? Number(signalStrength[1]) / 100
                                  : symbol === "wired" && !connection.includes("available") ? 1 : 0

    Network.NetworkStatus {
        id: state
    }

    Network.ConnectionIcon {
        id: indicator
        connectivity: state.connectivity
    }
}
