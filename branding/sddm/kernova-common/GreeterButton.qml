import QtQuick
import QtQuick.Controls.Basic

Button {
    id: button

    property string symbol
    property color ink
    property color surface: "transparent"
    property color outline: "transparent"
    property color highlight
    property real cornerRadius: 0
    property real iconSize: 40
    property bool solidIcon: false
    property bool stacked: false
    property bool startAligned: false

    hoverEnabled: true
    Accessible.name: text
    padding: 0

    background: Rectangle {
        radius: button.cornerRadius
        color: button.down ? Qt.darker(button.surface, 1.18) : button.surface
        border.width: button.outline.a > 0 ? 2 : 0
        border.color: button.outline

        Rectangle {
            anchors.fill: parent
            radius: parent.radius
            color: button.hovered ? Qt.rgba(button.ink.r, button.ink.g, button.ink.b, 0.09) : "transparent"
            border.width: button.activeFocus && button.focusReason !== Qt.MouseFocusReason ? 3 : 0
            border.color: button.highlight
        }
    }

    contentItem: Item {
        opacity: button.enabled ? 1 : 0.45

        GreeterIcon {
            id: glyph

            visible: button.symbol !== ""
            symbol: button.symbol
            solid: button.solidIcon
            ink: button.ink
            width: button.iconSize
            height: width
            x: button.stacked || button.symbol === "arrow" ? (parent.width - width) / 2
               : button.startAligned ? 0 : (parent.width - width - 16 - caption.width) / 2
            y: button.stacked ? (parent.height - height - caption.height - 2) / 2 : (parent.height - height) / 2
        }

        Text {
            id: caption

            visible: button.symbol !== "arrow"
            text: button.text
            textFormat: Text.PlainText
            color: button.ink
            font: button.font
            x: !glyph.visible || button.stacked ? (parent.width - width) / 2 : glyph.x + glyph.width + 16
            y: button.stacked ? glyph.y + glyph.height + 2 : (parent.height - height) / 2
        }
    }
}
