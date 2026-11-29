import QtQuick
import org.kde.plasma.private.battery

Item {
    readonly property real charge: battery.hasCumulative ? battery.percent / 100 : -1

    BatteryControlModel {
        id: battery
    }
}
