import QtQuick

Canvas {
    id: icon

    property string symbol
    property color ink: "white"
    property real level: 1
    property bool solid: false

    onInkChanged: requestPaint()
    onSymbolChanged: requestPaint()
    onLevelChanged: requestPaint()
    onSolidChanged: requestPaint()
    onWidthChanged: requestPaint()
    onHeightChanged: requestPaint()

    function strokePath(ctx, path) {
        ctx.beginPath()
        ctx.path = path
        ctx.stroke()
    }

    onPaint: {
        const ctx = getContext("2d")
        ctx.reset()
        const size = Math.min(width, height)
        ctx.translate((width - size) / 2, (height - size) / 2)
        ctx.scale(size / 24, size / 24)
        ctx.fillStyle = ink
        ctx.strokeStyle = ink
        ctx.lineWidth = 1.7
        ctx.lineCap = "round"
        ctx.lineJoin = "round"
        ctx.beginPath()

        switch (symbol) {
        case "mark":
            const gradient = ctx.createLinearGradient(2, 23, 21, 2)
            gradient.addColorStop(0, "#19c897")
            gradient.addColorStop(1, "#7affd3")
            ctx.fillStyle = gradient
            ctx.path = "M 1 19 L 17 2 H 24 L 5 22 H 1 Z M 2 14 V 6 L 7 2 V 9 Z M 12 17 L 16 13 L 24 22 H 17 Z"
            ctx.fill()
            break
        case "arrow":
            ctx.lineWidth = solid ? 3 : 1.7
            strokePath(ctx, "M 3 12 H 20 M 12 4 L 20 12 L 12 20")
            break
        case "sleep":
            ctx.path = "M 21 15.5 A 9.7 9.7 0 1 1 11.2 2 A 8 8 0 0 0 21 15.5 Z"
            if (solid)
                ctx.fill()
            else
                ctx.stroke()
            break
        case "users":
            if (solid) {
                ctx.path = "M 11 8 A 3.5 3.5 0 1 1 4 8 A 3.5 3.5 0 0 1 11 8 M 1 19 A 6.5 6 0 0 1 14 19 H 1 Z M 20.5 8 A 3.5 3.5 0 1 1 13.5 8 A 3.5 3.5 0 0 1 20.5 8 M 15.5 19 A 8 7 0 0 0 12.6 14.4 A 6.6 5.5 0 0 1 23 19 Z"
                ctx.fill()
                break
            }
            strokePath(ctx, "M 14.5 7 A 4 4 0 1 1 6.5 7 A 4 4 0 0 1 14.5 7 M 2.5 21 V 19 A 8 8 0 0 1 18.5 19 V 21 Z M 17 3.4 A 3.7 3.7 0 0 1 17 10.6 M 18 13 A 6.5 6.5 0 0 1 22.5 19.3 V 21")
            break
        case "wifi":
            ctx.lineWidth = 2.25
            const rings = ["M 9 15.5 Q 12 12.6 15 15.5", "M 5.5 12 Q 12 5.8 18.5 12", "M 2 8.5 Q 12 -1 22 8.5"]
            for (let i = 0; i < rings.length; i++) {
                ctx.globalAlpha = level > i / 3 ? 1 : 0.35
                strokePath(ctx, rings[i])
            }
            ctx.globalAlpha = level > 0 ? 1 : 0.35
            ctx.beginPath()
            ctx.arc(12, 19, 1.5, 0, 2 * Math.PI)
            ctx.fill()
            break
        case "wired":
            ctx.globalAlpha = level > 0 ? 1 : 0.35
            strokePath(ctx, "M 3 5 H 21 V 16 H 3 Z M 8 21 H 16 M 12 16 V 21 M 7 9 H 8 M 11 9 H 12 M 15 9 H 16")
            break
        case "battery":
            ctx.translate(-3, 0)
            ctx.scale(1.25, 1)
            ctx.lineWidth = 1.25
            strokePath(ctx, "M 2 6 H 20 Q 21 6 21 7 V 17 Q 21 18 20 18 H 2 Q 1 18 1 17 V 7 Q 1 6 2 6 Z M 22 9 H 23 V 15 H 22")
            ctx.fillRect(3, 8, 16 * level, 8)
            break
        }
    }
}
