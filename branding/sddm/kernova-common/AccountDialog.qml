import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

Dialog {
    id: picker

    required property var accounts
    required property var sessions
    required property bool showAccounts
    required property int selectedAccount
    required property int selectedSession
    required property string manualUsername
    required property color surface
    required property color ink
    required property color accent
    required property string typeface
    property bool typingUsername: false

    signal accountChosen(int index, string username, int session)

    objectName: "accountDialog"
    title: qsTr("Switch User")
    modal: true
    focus: true
    padding: 22
    spacing: 14
    anchors.centerIn: parent
    width: Math.min(490, parent.width - 24)
    closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutside
    palette.window: surface
    palette.windowText: ink
    palette.base: surface
    palette.text: ink
    palette.button: surface
    palette.buttonText: ink
    palette.highlight: accent
    palette.highlightedText: surface
    font.family: typeface
    font.pixelSize: 17

    onAboutToShow: {
        typingUsername = !showAccounts || manualUsername.length > 0
        accountBox.currentIndex = selectedAccount
        sessionBox.currentIndex = selectedSession
        usernameField.text = manualUsername
    }
    onOpened: {
        if (typingUsername)
            usernameField.forceActiveFocus()
        else
            accountBox.forceActiveFocus()
    }
    onClosed: usernameField.clear()

    function applySelection() {
        const username = usernameField.text.trim()
        if (typingUsername ? !username : accountBox.currentIndex < 0)
            return
        accountChosen(typingUsername ? -1 : accountBox.currentIndex,
                      typingUsername ? username : "", sessionBox.currentIndex)
        close()
    }

    background: Rectangle {
        color: picker.surface
        border.color: picker.accent
        border.width: 1
        radius: 18
    }

    header: Label {
        topPadding: 20
        leftPadding: 22
        rightPadding: 22
        color: picker.ink
        text: picker.title
        font.family: picker.typeface
        font.pixelSize: 25
        font.weight: Font.DemiBold
    }

    contentItem: ColumnLayout {
        spacing: 11

        Label {
            text: picker.typingUsername ? qsTr("Username") : qsTr("Account")
        }

        ComboBox {
            id: accountBox

            objectName: "accountBox"
            visible: !picker.typingUsername
            Layout.fillWidth: true
            model: picker.showAccounts ? picker.accounts : null
            textRole: "name"
            Accessible.name: qsTr("Account")
            popup.height: Math.min(220, implicitHeight)
        }

        TextField {
            id: usernameField

            objectName: "manualUsername"
            visible: picker.typingUsername
            Layout.fillWidth: true
            placeholderText: qsTr("Username")
            Accessible.name: placeholderText
            inputMethodHints: Qt.ImhNoAutoUppercase | Qt.ImhNoPredictiveText
            onAccepted: picker.applySelection()
        }

        Button {
            objectName: "toggleManualUsername"
            visible: picker.showAccounts
            text: picker.typingUsername ? qsTr("Choose an account") : qsTr("Use another username")
            onClicked: {
                picker.typingUsername = !picker.typingUsername
                if (picker.typingUsername)
                    usernameField.forceActiveFocus()
                else
                    accountBox.forceActiveFocus()
            }
        }

        Label {
            visible: sessionBox.visible
            text: qsTr("Desktop session")
        }

        ComboBox {
            id: sessionBox

            objectName: "sessionBox"
            visible: count > 1
            Layout.fillWidth: true
            model: picker.sessions
            textRole: "name"
            Accessible.name: qsTr("Desktop session")
            popup.height: Math.min(220, implicitHeight)
        }

        RowLayout {
            Layout.alignment: Qt.AlignRight

            Button {
                text: qsTr("Cancel")
                onClicked: picker.close()
            }

            Button {
                objectName: "chooseAccount"
                text: qsTr("Continue")
                enabled: picker.typingUsername ? usernameField.text.trim().length > 0 : accountBox.currentIndex >= 0
                onClicked: picker.applySelection()
            }
        }
    }
}
