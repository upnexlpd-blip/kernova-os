import QtQuick

Canvas {
    id: glass

    required property url artwork
    required property real sceneWidth
    required property real sceneHeight
    required property real cornerRadius

    readonly property real artworkScale: Math.max(sceneWidth / 1672, sceneHeight / 941)
    readonly property real offsetX: (sceneWidth - 1672 * artworkScale) / 2
    readonly property real offsetY: (sceneHeight - 941 * artworkScale) / 2

    onImageLoaded: requestPaint()
    onArtworkScaleChanged: requestPaint()
    onOffsetXChanged: requestPaint()
    onOffsetYChanged: requestPaint()
    Component.onCompleted: {
        if (artwork.toString())
            loadImage(artwork)
    }

    onPaint: {
        const ctx = getContext("2d")
        ctx.reset()
        if (!isImageLoaded(artwork))
            return

        ctx.beginPath()
        ctx.roundedRect(0, 0, width, height, cornerRadius, cornerRadius)
        ctx.clip()
        // Match the scale and crop of the full-screen wallpaper.
        ctx.drawImage(artwork, offsetX - parent.x, offsetY - parent.y,
                      1672 * artworkScale, 941 * artworkScale)
    }
}
