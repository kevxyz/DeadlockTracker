import QtQuick
import "../theme"

// Bloque de carga con brillo deslizante (se apaga con "Reducir movimiento" o modo rendimiento).
Rectangle {
    id: root
    property bool shimmer: Theme.motion
    radius: Theme.radiusSm
    color: Theme.bg2
    clip: true

    Rectangle {
        id: sweep
        width: parent.width * 0.55
        height: parent.height
        visible: root.shimmer
        gradient: Gradient {
            orientation: Gradient.Horizontal
            GradientStop { position: 0.0; color: "transparent" }
            GradientStop { position: 0.5; color: Qt.rgba(0.95, 0.90, 0.82, 0.07) }
            GradientStop { position: 1.0; color: "transparent" }
        }
        XAnimator on x {
            from: -sweep.width
            to: root.width
            duration: 1100
            loops: Animation.Infinite
            running: root.shimmer && root.visible
            easing.type: Easing.InOutQuad
        }
    }
    Rectangle {
        anchors.fill: parent
        anchors.margins: 1
        color: "transparent"
        border.color: Theme.alpha(Theme.brass, 0.18)
        border.width: 1
    }
}
