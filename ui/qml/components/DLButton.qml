import QtQuick
import Deadlock 1.0
import "../theme"

// Boton angular con foco visible y teclado (Enter/Espacio).
Item {
    id: root
    property string text: ""
    property string icon: ""
    property string kind: "ghost"      // primary | ghost
    property bool compact: false
    property bool busy: false          // gira el icono mientras hay una tarea en curso
    signal clicked()

    readonly property bool primary: kind === "primary"
    readonly property bool hovered: mouse.containsMouse
    readonly property bool down: mouse.pressed
    readonly property int fontPx: compact ? 12 : 13

    implicitHeight: compact ? 32 : Theme.controlH
    implicitWidth: row.implicitWidth + (compact ? 26 : 38)
    opacity: enabled ? 1 : 0.4
    activeFocusOnTab: true
    Accessible.role: Accessible.Button
    Accessible.name: text
    Accessible.onPressAction: if (root.enabled) root.clicked()

    DLSurface {
        anchors.fill: parent
        corner: root.compact ? Theme.radiusSm : 8
        showAccent: false
        fillTop: root.primary
            ? (root.down ? Theme.accentDeep : (root.hovered && root.enabled ? Theme.highlight : Theme.accent))
            : (root.hovered && root.enabled ? Theme.bg3 : Theme.panel)
        fillBottom: root.primary
            ? (root.down ? Theme.accentDeep : (root.hovered && root.enabled ? Theme.accentSoft : Theme.accent))
            : (root.hovered && root.enabled ? Theme.bg3 : Theme.panelDeep)
        line: root.primary ? Theme.alpha(Theme.highlight, 0.6) : Theme.alpha(Theme.text, root.hovered && root.enabled ? 0.45 : 0.22)
        accent: root.primary ? Theme.highlight : Theme.accent
    }

    Row {
        id: row
        anchors.centerIn: parent
        spacing: 7
        DLIcon {
            visible: root.icon !== ""
            name: root.icon
            size: root.compact ? 13 : 15
            tint: root.primary ? Theme.bg0 : (root.hovered ? Theme.highlight : Theme.text)
            anchors.verticalCenter: parent.verticalCenter
            RotationAnimator on rotation {
                from: 0
                to: 360
                duration: 900
                loops: Animation.Infinite
                running: root.busy && Theme.motion && root.visible
            }
        }
        Text {
            visible: root.text !== ""
            text: qsTr(root.text).toUpperCase()
            color: root.primary ? Theme.bg0 : (root.hovered ? Theme.highlight : Theme.text)
            font.family: Theme.fBody
            font.weight: Font.DemiBold
            font.pixelSize: root.fontPx
            font.letterSpacing: 1.3
            anchors.verticalCenter: parent.verticalCenter
        }
    }

    Rectangle {
        anchors.fill: parent
        anchors.margins: -3
        radius: (root.compact ? Theme.radiusSm : 8) + 3
        color: "transparent"
        border.color: Theme.highlight
        border.width: 2
        visible: root.activeFocus
    }

    scale: root.hovered && root.enabled && !root.down ? 1.015 : 1.0
    Behavior on scale {
        enabled: Theme.motion
        NumberAnimation { duration: Theme.durFast; easing.type: Easing.OutCubic }
    }

    MouseArea {
        id: mouse
        anchors.fill: parent
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        enabled: root.enabled
        onEntered: Audio.play("hover")
        onClicked: {
            Audio.play("click")
            root.clicked()
        }
    }
    Keys.onReturnPressed: if (root.enabled) root.clicked()
    Keys.onSpacePressed: if (root.enabled) root.clicked()
}
