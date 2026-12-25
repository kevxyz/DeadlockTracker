import QtQuick
import "../theme"

// Deslizador horizontal con teclado (izquierda/derecha) y arrastre del raton.
Item {
    id: root
    property real value: 0
    property real minimum: 0
    property real maximum: 100
    property real step: 5
    signal moved(real value)

    implicitWidth: 200
    implicitHeight: 28
    activeFocusOnTab: true
    Accessible.role: Accessible.Slider
    Accessible.name: qsTr("Volumen")
    Accessible.onPressAction: root.nudge(root.step)

    readonly property real ratio: root.maximum > root.minimum
        ? Math.max(0, Math.min(1, (root.value - root.minimum) / (root.maximum - root.minimum)))
        : 0
    readonly property bool hovered: mouse.containsMouse

    function _set(raw) {
        var snapped = Math.round((raw - root.minimum) / root.step) * root.step + root.minimum
        var clamped = Math.max(root.minimum, Math.min(root.maximum, snapped))
        if (clamped !== root.value) root.moved(clamped)
    }
    function nudge(delta) {
        if (!root.enabled) return
        root._set(root.value + delta)
    }

    Rectangle {
        id: track
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.verticalCenter: parent.verticalCenter
        height: 4
        radius: 2
        color: Theme.alpha(Theme.text, 0.16)
    }
    Rectangle {
        anchors.left: track.left
        anchors.verticalCenter: track.verticalCenter
        height: 4
        radius: 2
        width: Math.round(track.width * root.ratio)
        color: Theme.accent
    }
    Rectangle {
        width: 16
        height: 16
        radius: 8
        anchors.verticalCenter: track.verticalCenter
        x: Math.round((track.width - width) * root.ratio)
        color: root.hovered || mouse.pressed ? Theme.highlight : Theme.accent
        border.width: 1
        border.color: Theme.alpha(Theme.bg0, 0.7)
        Behavior on color {
            enabled: Theme.motion
            ColorAnimation { duration: Theme.durFast }
        }
    }
    Rectangle {
        anchors.fill: parent
        anchors.margins: -2
        radius: Theme.radiusSm
        color: "transparent"
        border.color: Theme.highlight
        border.width: 2
        visible: root.activeFocus
    }
    MouseArea {
        id: mouse
        anchors.fill: parent
        anchors.leftMargin: 8
        anchors.rightMargin: 8
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        enabled: root.enabled
        onPressed: (event) => root._set(root.minimum + (event.x / width) * (root.maximum - root.minimum))
        onPositionChanged: (event) => { if (pressed) root._set(root.minimum + (event.x / width) * (root.maximum - root.minimum)) }
    }
    Keys.onLeftPressed: root.nudge(-root.step)
    Keys.onRightPressed: root.nudge(root.step)
    Keys.onDownPressed: root.nudge(-root.step)
    Keys.onUpPressed: root.nudge(root.step)
}
