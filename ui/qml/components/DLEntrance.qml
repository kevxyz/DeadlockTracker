import QtQuick
import "../theme"

// Entrada escalonada de tarjetas: opacidad + desplazamiento visual con retraso de 30 ms.
// El desplazamiento usa Translate (no toca `y`), asi no pelea con Column/Row/GridView.
Item {
    id: root
    property int order: 0
    property bool rise: true
    property bool firstFrame: true
    default property alias content: inner.data

    opacity: 0
    transform: Translate { id: riseShift; y: 0 }

    Item {
        id: inner
        anchors.fill: parent
    }

    function play() {
        if (!root.firstFrame || !Theme.motion) {
            root.opacity = 1
            return
        }
        root.firstFrame = false
        delay.start()
    }
    // repite la entrada (p. ej. al abrir una ficha o un panel cargado tarde)
    function replay() {
        root.firstFrame = true
        root.opacity = 0
        riseShift.y = 0
        root.play()
    }

    Timer {
        id: delay
        repeat: false
        interval: Math.min(root.order, Theme.maxStagger) * Theme.stagger
        onTriggered: {
            fade.restart()
            if (root.rise) riseAnim.restart()
        }
    }
    OpacityAnimator {
        id: fade
        target: root
        from: 0
        to: 1
        duration: Theme.durBase
        easing.type: Easing.OutCubic
    }
    NumberAnimation {
        id: riseAnim
        target: riseShift
        property: "y"
        from: 10
        to: 0
        duration: Theme.durBase
        easing.type: Easing.OutCubic
    }
    Component.onCompleted: play()
}
