import QtQuick
import "../theme"

// Efecto de victoria o derrota sobre el cartel de la partida:
// anillo que se expande, destellos que salen del centro y un velo del color del resultado.
// Se reproduce una vez al abrir el detalle; con "Reducir movimiento" no se muestra.
Item {
    id: root
    property bool won: true
    property bool active: false
    property color tint: root.won ? Theme.gold : Theme.lossLight
    readonly property bool canRun: active && Theme.motion && Theme.effects

    opacity: 0

    // anillo que se expande desde la insignia de resultado
    Rectangle {
        id: ring
        x: Math.round(root.width * 0.06)
        y: Math.round(root.height * 0.5 - height / 2)
        width: Math.round(root.height * 0.62)
        height: width
        radius: width / 2
        color: "transparent"
        border.width: 2
        border.color: root.tint
        opacity: 0
        transform: Scale { id: ringScale; origin.x: ring.width / 2; origin.y: ring.height / 2; xScale: 0.35; yScale: 0.35 }
    }

    // velo del color del resultado (barrido suave sobre el cartel)
    Rectangle {
        anchors.fill: parent
        opacity: 0
        gradient: Gradient {
            orientation: Gradient.Horizontal
            GradientStop { position: 0.0; color: Theme.alpha(root.tint, 0.22) }
            GradientStop { position: 0.45; color: Theme.alpha(root.tint, 0.05) }
            GradientStop { position: 1.0; color: "transparent" }
        }
    }

    // destellos que salen en abanico desde el centro del cartel
    Item {
        x: Math.round(root.width * 0.22)
        y: Math.round(root.height * 0.5)
        Repeater {
            model: 14
            Rectangle {
                width: index % 3 === 0 ? 4 : 2
                height: width
                radius: width / 2
                color: index % 2 === 0 ? Theme.highlight : root.tint
                visible: false
                opacity: 0
                transform: Translate { id: shard; x: 0; y: 0 }
            }
        }
    }

    SequentialAnimation {
        id: fx
        running: false
        PauseAnimation { duration: 180 }
        ParallelAnimation {
            NumberAnimation { target: root; property: "opacity"; from: 0; to: 1; duration: 420; easing.type: Easing.OutCubic }
            NumberAnimation { target: ring; property: "opacity"; from: 0.85; to: 0; duration: 900; easing.type: Easing.OutCubic }
            NumberAnimation { target: ringScale; property: "xScale"; from: 0.35; to: 1.65; duration: 900; easing.type: Easing.OutCubic }
            NumberAnimation { target: ringScale; property: "yScale"; from: 0.35; to: 1.65; duration: 900; easing.type: Easing.OutCubic }
        }
        NumberAnimation { target: root; property: "opacity"; to: 0; duration: 700; easing.type: Easing.InOutCubic }
    }

    function play() {
        if (!canRun) {
            opacity = 0
            return
        }
        fx.restart()
    }

    onActiveChanged: if (active) play()
    Component.onCompleted: if (active) play()
}
