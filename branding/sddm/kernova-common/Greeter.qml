import QtQuick
import QtQuick.Controls.Basic
import QtQml.Models
import "ThemeLayout.js" as Layout

Item {
    id: greeter

    required property string theme
    required property url wallpaper
    required property var backend
    required property var accounts
    required property var sessions
    property url defaultAvatar
    property url glassArtwork

    // The greeter can be previewed with a fixed clock and hardware state.
    property var previewTime: null
    property var previewStatus: null

    readonly property var style: Layout.themes[theme]
    readonly property bool aurora: theme === "aurora-glass"
    readonly property bool ohrid: theme === "ohrid-dawn"
    readonly property bool carbon: theme === "carbon"
    readonly property bool porcelain: theme === "porcelain"
    readonly property bool orbit: theme === "orbit"
    readonly property string sans: "Inter"
    readonly property string typeface: ohrid ? "Noto Serif" : sans
    readonly property real uiScale: Math.min(width / 1672, height / 941) || 1
    readonly property var places: Layout.positions(theme, scene.width, scene.height)
    readonly property bool showAccounts: accounts.count > 0 && accounts.containsAllUsers
                                         && accounts.count <= accounts.disableAvatarsThreshold
    property int accountIndex: validIndex(accounts.lastIndex, accounts.count)
    property int sessionIndex: validIndex(sessions.lastIndex, sessions.count)
    property string manualUsername: showAccounts ? "" : accounts.lastUser
    readonly property var profile: profiles.count > accountIndex && accountIndex >= 0 && !manualUsername
                                   ? profiles.objectAt(accountIndex) : null
    readonly property string username: profile ? profile.loginName : manualUsername
    readonly property string displayName: profile ? profile.fullName || profile.loginName : username
    property bool pending: false
    property string notice: ""
    property date now: new Date()

    readonly property bool passwordTabFocus: password.activeFocus
        && (password.focusReason === Qt.TabFocusReason || password.focusReason === Qt.BacktabFocusReason)

    width: 1672
    height: 941
    clip: true

    function validIndex(index, count) {
        return index >= 0 && index < count ? index : count > 0 ? 0 : -1
    }

    function changeUser() {
        password.clear()
        notice = ""
        accountDialog.open()
    }

    function signIn() {
        if (pending)
            return
        if (!username) {
            changeUser()
            return
        }
        if (sessionIndex < 0) {
            notice = qsTr("No desktop session is available.")
            return
        }

        const secret = password.text
        pending = true
        notice = qsTr("Signing in…")
        password.clear()
        backend.login(username, secret, sessionIndex)
    }

    function focusSignIn() {
        if (username)
            password.forceActiveFocus()
        else
            switchUserButton.forceActiveFocus()
    }

    Component.onCompleted: Qt.callLater(focusSignIn)

    FontLoader {
        id: condensed

        source: greeter.carbon ? Qt.resolvedUrl("Anton-Regular.ttf") : ""
    }

    Instantiator {
        id: profiles

        model: greeter.showAccounts ? greeter.accounts : null

        delegate: QtObject {
            required property string name
            required property string realName
            required property string icon

            readonly property string loginName: name
            readonly property string fullName: realName
            readonly property string face: /\/faces\/\.face\.icon$/.test(icon) ? "" : icon
        }
    }

    Timer {
        interval: 1000
        repeat: true
        running: !greeter.previewTime
        onTriggered: greeter.now = new Date()
    }

    Connections {
        target: greeter.backend

        function onLoginFailed() {
            greeter.pending = false
            greeter.notice = qsTr("Sign-in failed. Try again.")
            greeter.focusSignIn()
        }

        function onLoginSucceeded() {
            greeter.notice = ""
        }
    }

    Rectangle {
        anchors.fill: parent
        color: greeter.style.paper
        gradient: greeter.ohrid ? ohridPaper : null
    }

    Gradient {
        id: ohridPaper

        GradientStop { position: 0; color: "#f9eddf" }
        GradientStop { position: 0.53; color: "#fbf0e4" }
        GradientStop { position: 1; color: "#f8ece0" }
    }

    Image {
        x: greeter.ohrid ? 499 * greeter.uiScale : 0
        width: parent.width - x
        height: parent.height
        source: greeter.wallpaper
        fillMode: Image.PreserveAspectCrop
        horizontalAlignment: greeter.ohrid ? Image.AlignRight : Image.AlignHCenter
        mipmap: true
    }

    Item {
        id: scene

        width: greeter.width / greeter.uiScale
        height: greeter.height / greeter.uiScale
        scale: greeter.uiScale
        transformOrigin: Item.TopLeft

        SceneItem {
            visible: greeter.aurora
            box: greeter.places.mark || [0, 0, 0, 0]

            GreeterIcon {
                anchors.fill: parent
                symbol: "mark"
            }
        }

        SceneItem {
            box: greeter.places.brand

            Text {
                anchors.fill: parent
                verticalAlignment: Text.AlignVCenter
                text: "KERNOVA OS"
                color: greeter.style.ink
                font.family: greeter.carbon ? condensed.name : greeter.sans
                font.weight: greeter.carbon ? Font.Normal : greeter.orbit ? Font.Medium : Font.DemiBold
                font.letterSpacing: greeter.ohrid ? 1.7 : greeter.orbit ? 1.15 : greeter.carbon ? 1.2 : 0
                font.pixelSize: greeter.style.brandSize
                transform: Scale { xScale: greeter.carbon ? 1.13 : 1 }
            }
        }

        HardwareStatus {
            anchors.right: parent.right
            anchors.rightMargin: greeter.porcelain ? 46 : 32
            y: greeter.places.statusY
            ink: greeter.ohrid ? "#fff9f4" : greeter.style.ink
            preview: greeter.previewStatus
        }

        SceneItem {
            box: greeter.places.clock

            Text {
                anchors.fill: parent
                objectName: "clock"
                text: Qt.formatTime(greeter.previewTime || greeter.now, "HH:mm")
                verticalAlignment: Text.AlignVCenter
                horizontalAlignment: greeter.aurora || greeter.orbit ? Text.AlignHCenter
                                     : greeter.porcelain ? Text.AlignRight : Text.AlignLeft
                color: greeter.style.ink
                font.family: greeter.carbon ? condensed.name : greeter.typeface
                font.weight: greeter.style.clockWeight
                font.pixelSize: greeter.style.clockSize
                font.letterSpacing: greeter.carbon ? 1 : 0
                transform: Scale { xScale: greeter.carbon ? 0.83 : 1 }
            }
        }

        SceneItem {
            box: greeter.places.date

            Text {
                anchors.fill: parent
                objectName: "date"
                text: (greeter.previewTime || greeter.now).toLocaleDateString(Qt.locale(), "dddd, MMMM d")
                verticalAlignment: Text.AlignVCenter
                horizontalAlignment: greeter.aurora || greeter.orbit ? Text.AlignHCenter
                                     : greeter.porcelain ? Text.AlignRight : Text.AlignLeft
                color: greeter.style.ink
                font.family: greeter.typeface
                font.weight: greeter.ohrid ? Font.Medium : Font.Normal
                font.pixelSize: greeter.style.dateSize
                fontSizeMode: Text.HorizontalFit
                minimumPixelSize: 24
            }
        }

        SceneItem {
            visible: !!greeter.places.panel
            box: greeter.places.panel || [0, 0, 0, 0]

            GlassBackdrop {
                visible: greeter.aurora
                anchors.fill: parent
                artwork: greeter.glassArtwork
                sceneWidth: scene.width
                sceneHeight: scene.height
                cornerRadius: greeter.style.panelRadius || 0
            }

            Rectangle {
                anchors.fill: parent
                radius: greeter.style.panelRadius || 0
                color: greeter.style.panelFill || "transparent"
                border.width: 1.5
                border.color: greeter.style.panelStroke || "transparent"
                gradient: Gradient {
                    GradientStop { position: 0; color: greeter.style.panelFill || "transparent" }
                    GradientStop { position: 1; color: greeter.style.panelBottom || "transparent" }
                }
            }
        }

        Repeater {
            model: greeter.places.dividers || []

            SceneItem {
                required property var modelData

                box: modelData

                Rectangle {
                    anchors.fill: parent
                    color: greeter.style.panelStroke
                }
            }
        }

        SceneItem {
            box: greeter.places.avatar

            ProfileAvatar {
                anchors.fill: parent
                displayName: greeter.displayName
                face: greeter.profile ? greeter.profile.face : ""
                fallback: greeter.defaultAvatar
                color: greeter.style.avatarFill
                ink: greeter.style.avatarInk
                outline: greeter.style.avatarStroke
                typeface: greeter.sans
                square: greeter.carbon
            }
        }

        SceneItem {
            box: greeter.places.name

            Text {
                anchors.fill: parent
                objectName: "profileName"
                text: greeter.displayName || qsTr("Sign in")
                textFormat: Text.PlainText
                verticalAlignment: Text.AlignVCenter
                horizontalAlignment: greeter.aurora || greeter.ohrid ? Text.AlignHCenter : Text.AlignLeft
                color: greeter.style.ink
                font.family: greeter.typeface
                font.pixelSize: greeter.style.nameSize
                font.weight: greeter.ohrid ? Font.Normal : greeter.orbit ? Font.Medium : Font.DemiBold
                fontSizeMode: Text.HorizontalFit
                minimumPixelSize: 28
                elide: Text.ElideRight
            }
        }

        SceneItem {
            id: fieldSlot

            box: greeter.places.field

            Rectangle {
                anchors.fill: parent
                radius: greeter.style.fieldRadius
                color: greeter.style.fieldFill
                border.width: greeter.porcelain ? 3.5 : greeter.carbon ? 2 : 1.5
                border.color: greeter.passwordTabFocus
                              ? greeter.style.accent : greeter.style.fieldStroke

                Rectangle {
                    visible: greeter.ohrid
                    width: parent.width
                    height: 2
                    anchors.bottom: parent.bottom
                    color: greeter.passwordTabFocus
                           ? greeter.style.accent : greeter.style.ink
                }
            }

            TextField {
                id: password

                anchors.left: parent.left
                anchors.top: parent.top
                anchors.bottom: parent.bottom
                width: parent.width - (greeter.places.arrow && !greeter.carbon ? greeter.places.arrow[2] + 12 : 0)
                objectName: "password"
                background: null
                color: greeter.style.ink
                placeholderText: qsTr("Password")
                placeholderTextColor: greeter.style.placeholder
                Accessible.name: placeholderText
                echoMode: TextInput.Password
                inputMethodHints: Qt.ImhHiddenText | Qt.ImhSensitiveData | Qt.ImhNoPredictiveText | Qt.ImhNoAutoUppercase
                enabled: !greeter.pending && greeter.username.length > 0
                activeFocusOnTab: true
                leftPadding: greeter.style.fieldInset
                rightPadding: 8
                font.family: greeter.typeface
                font.pixelSize: greeter.style.inputSize
                onAccepted: greeter.signIn()
                onTextEdited: greeter.notice = ""
            }
        }

        SceneItem {
            visible: !!greeter.places.arrow
            box: greeter.places.arrow || [0, 0, 0, 0]

            GreeterButton {
                anchors.fill: parent
                objectName: "submitArrow"
                text: qsTr("Sign in")
                symbol: "arrow"
                solidIcon: greeter.carbon
                iconSize: greeter.carbon ? 51 : greeter.orbit ? 47 : greeter.porcelain ? 37 : 27
                ink: greeter.style.arrowInk || greeter.style.ink
                surface: greeter.style.arrowFill || "transparent"
                highlight: greeter.style.accent
                cornerRadius: greeter.style.arrowRadius || 0
                enabled: !greeter.pending
                onClicked: greeter.signIn()
            }
        }

        SceneItem {
            visible: !!greeter.places.signIn
            box: greeter.places.signIn || [0, 0, 0, 0]

            GreeterButton {
                anchors.fill: parent
                objectName: "signIn"
                text: qsTr("Sign in")
                ink: greeter.ohrid ? "#fff5e8" : greeter.style.ink
                surface: greeter.ohrid ? "#bd4b25" : "#9b0b242c"
                outline: greeter.ohrid ? "#fff5e8" : greeter.style.accent
                highlight: greeter.style.accent
                cornerRadius: greeter.ohrid ? 18 : height / 2
                font.family: greeter.typeface
                font.pixelSize: greeter.ohrid ? 35 : 25
                font.weight: Font.DemiBold
                enabled: !greeter.pending
                onClicked: greeter.signIn()
            }
        }

        SceneItem {
            box: greeter.places.sleep

            GreeterButton {
                anchors.fill: parent
                objectName: "sleep"
                text: qsTr("Sleep")
                symbol: "sleep"
                solidIcon: greeter.carbon
                iconSize: greeter.ohrid || greeter.carbon ? 39 : 45
                ink: greeter.style.ink
                outline: greeter.carbon ? "#d7d7d7" : "transparent"
                highlight: greeter.style.accent
                stacked: greeter.aurora
                startAligned: greeter.ohrid || greeter.porcelain || greeter.orbit
                font.family: greeter.typeface
                font.pixelSize: greeter.style.actionSize
                font.weight: greeter.porcelain ? Font.Medium : Font.Normal
                enabled: greeter.backend.canSuspend && !greeter.pending
                onClicked: greeter.backend.suspend()
            }
        }

        SceneItem {
            box: greeter.places.switchUser

            GreeterButton {
                id: switchUserButton

                anchors.fill: parent
                objectName: "switchUser"
                text: qsTr("Switch User")
                symbol: "users"
                solidIcon: greeter.carbon
                iconSize: greeter.ohrid ? 41 : 49
                ink: greeter.style.ink
                outline: greeter.carbon ? "#d7d7d7" : "transparent"
                highlight: greeter.style.accent
                stacked: greeter.aurora
                startAligned: greeter.ohrid || greeter.porcelain || greeter.orbit
                font.family: greeter.typeface
                font.pixelSize: greeter.style.actionSize
                font.weight: greeter.porcelain ? Font.Medium : Font.Normal
                enabled: !greeter.pending
                onClicked: greeter.changeUser()
            }
        }

        Text {
            objectName: "loginNotice"
            visible: text.length > 0
            x: fieldSlot.x
            y: greeter.orbit ? greeter.places.panel[1] - height - 4 : fieldSlot.y + fieldSlot.height + 2
            width: greeter.carbon || greeter.orbit ? fieldSlot.width + 80 : fieldSlot.width
            height: 25
            text: greeter.notice
            textFormat: Text.PlainText
            verticalAlignment: Text.AlignVCenter
            horizontalAlignment: greeter.aurora || greeter.ohrid || greeter.orbit ? Text.AlignHCenter : Text.AlignLeft
            color: greeter.ohrid || greeter.porcelain ? greeter.style.accent : greeter.style.ink
            font.family: greeter.sans
            font.pixelSize: 19
            fontSizeMode: Text.HorizontalFit
            minimumPixelSize: 13
            Accessible.role: Accessible.StaticText

            Rectangle {
                anchors.fill: parent
                z: -1
                visible: greeter.orbit
                radius: 6
                color: greeter.style.paper
                opacity: 0.88
            }
        }
    }

    AccountDialog {
        id: accountDialog

        accounts: greeter.accounts
        sessions: greeter.sessions
        showAccounts: greeter.showAccounts
        selectedAccount: greeter.accountIndex
        selectedSession: greeter.sessionIndex
        manualUsername: greeter.manualUsername
        surface: greeter.style.paper
        ink: greeter.style.ink
        accent: greeter.style.accent
        typeface: greeter.sans
        onClosed: Qt.callLater(greeter.focusSignIn)

        onAccountChosen: (index, username, session) => {
            if (index >= 0)
                greeter.accountIndex = index
            greeter.manualUsername = username
            greeter.sessionIndex = session
        }
    }
}
