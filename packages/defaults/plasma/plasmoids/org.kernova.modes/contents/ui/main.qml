import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.plasma.plasmoid
import org.kde.plasma.components as PC
import org.kde.plasma.plasma5support as Support
import org.kde.kirigami as Kirigami

PlasmoidItem {
    id: root
    preferredRepresentation: compactRepresentation
    property string activeMode: ""
    property var saved: []
    readonly property string command: "/usr/bin/kernova-modes "
    toolTipMainText: i18n("KERNOVA Modes")
    toolTipSubText: activeMode || i18n("Switch or save a setup")
    onExpandedChanged: if (expanded) commands.connectSource(command + "list")

    function run(action) {
        root.expanded = false
        commands.connectSource(command + action)
    }
    Support.DataSource {
        id: commands
        engine: "executable"
        onNewData: (source, data) => {
            disconnectSource(source)
            if (source === root.command + "list") {
                if (data["exit code"] === 0) {
                    const state = JSON.parse(data.stdout)
                    root.activeMode = state.active || ""
                    root.saved = state.modes
                }
            } else {
                if (data["exit code"] !== 0)
                    root.failure = String(data.stderr || i18n("Could not apply mode")).trim()
                else
                    root.failure = ""
                connectSource(root.command + "list")
            }
        }
    }
    property string failure: ""
    compactRepresentation: PC.ToolButton {
        icon.name: "preferences-desktop-activities"
        Accessible.name: i18n("KERNOVA Modes")
        onClicked: root.expanded = !root.expanded
    }
    fullRepresentation: QQC2.ScrollView {
        id: scroll
        Layout.preferredWidth: Kirigami.Units.gridUnit * 18
        Layout.preferredHeight: Math.min(content.implicitHeight + Kirigami.Units.gridUnit, Kirigami.Units.gridUnit * 26)
        ColumnLayout {
            id: content
            width: scroll.availableWidth
            PC.Label {
                text: root.activeMode ? i18n("Active mode: %1", root.activeMode) : i18n("No active mode")
                Layout.fillWidth: true
                elide: Text.ElideRight
            }
            PC.ItemDelegate {
                Layout.fillWidth: true
                text: i18n("Save current setup as mode…")
                icon.name: "document-save-as"
                onClicked: root.run("save")
            }
            Kirigami.Separator { Layout.fillWidth: true }
            Repeater {
                model: ["Coding", "Gaming", "Studio"]
                PC.ItemDelegate {
                    required property string modelData
                    text: modelData
                    highlighted: root.activeMode === modelData
                    Layout.fillWidth: true
                    onClicked: root.run("activate " + modelData)
                }
            }
            Kirigami.Separator { Layout.fillWidth: true; visible: root.saved.length > 0 }
            Repeater {
                model: root.saved
                PC.ItemDelegate {
                    required property var modelData
                    text: modelData.name
                    highlighted: root.activeMode === modelData.name
                    Layout.fillWidth: true
                    onClicked: if (/^[0-9a-f]{32}$/.test(modelData.id)) root.run("activate " + modelData.id)
                }
            }
            Kirigami.Separator { Layout.fillWidth: true }
            PC.ItemDelegate {
                text: i18n("Manage modes…")
                Layout.fillWidth: true
                icon.name: "configure"
                onClicked: root.run("manage")
            }
            PC.Label {
                visible: !!root.failure
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                text: root.failure
            }
        }
    }
}
