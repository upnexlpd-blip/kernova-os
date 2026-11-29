import QtQuick

Rectangle {
    id: avatar

    property string displayName
    property url face
    property url fallback
    property color ink
    property color outline
    property string typeface
    property bool square

    radius: square ? 0 : width / 2
    Accessible.ignored: true

    Text {
        anchors.centerIn: parent
        text: Array.from(avatar.displayName.trim())[0]?.toLocaleUpperCase(Qt.locale()) || ""
        textFormat: Text.PlainText
        color: avatar.ink
        font.family: avatar.typeface
        font.pixelSize: avatar.width * 0.67
        font.weight: Font.DemiBold
    }

    Canvas {
        id: photo

        anchors.fill: parent
        property string preferred: avatar.face.toString()
        property string alternate: avatar.fallback.toString()

        onPreferredChanged: loadPhoto(preferred)
        onAlternateChanged: loadPhoto(alternate)
        onImageLoaded: requestPaint()
        Component.onCompleted: {
            loadPhoto(preferred)
            loadPhoto(alternate)
        }

        function loadPhoto(path) {
            if (path && !isImageLoaded(path))
                loadImage(path)
            requestPaint()
        }

        onPaint: {
            const ctx = getContext("2d")
            ctx.reset()
            const path = preferred && isImageLoaded(preferred) ? preferred : alternate
            if (!path || !isImageLoaded(path))
                return

            if (!avatar.square) {
                ctx.beginPath()
                ctx.arc(width / 2, height / 2, width / 2, 0, 2 * Math.PI)
                ctx.clip()
            }
            ctx.drawImage(path, 0, 0, width, height)
        }
    }

    Rectangle {
        anchors.fill: parent
        radius: avatar.radius
        color: "transparent"
        border.width: avatar.outline.a > 0 ? 2 : 0
        border.color: avatar.outline
    }
}
