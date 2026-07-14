import QtQuick
import "../theme"

// Medidor FPS / ms por cuadro (se activa con F3). Usa FrameAnimation (Qt 6.4+).
Rectangle {
    id: root
    property bool active: false
    property real fps: 0
    property real ms: 0

    visible: active
    width: 172
    height: 24
    color: Theme.alpha(Theme.bg0, 0.88)
    border.color: Theme.alpha(Theme.accent, 0.5)
    border.width: 1
    z: 200

    Text {
        anchors.centerIn: parent
        text: "FPS " + root.fps.toFixed(0) + " · " + root.ms.toFixed(1) + " ms"
        color: Theme.highlight
        font.family: Theme.fNum
        font.pixelSize: 13
        font.weight: Font.DemiBold
    }
    FrameAnimation {
        running: root.active && root.visible
        onTriggered: (frameTime, smoothFrameTime) => {
            var t = Number(frameTime)
            var s = Number(smoothFrameTime)
            if (t > 0) root.ms = root.ms === 0 ? t : root.ms * 0.88 + t * 0.12
            if (s > 0) root.fps = 1000 / s
        }
    }
}
