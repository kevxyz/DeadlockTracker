import QtQuick
import Deadlock 1.0
import "../theme"

// Interruptor en pildora: teclado con Espacio/Enter y anillo de foco.
Item {
    id: root
    Accessible.role: Accessible.CheckBox
    property bool checked: false
    signal toggled(bool checked)

    implicitWidth: 46
    implicitHeight: 24
    activeFocusOnTab: true
    Accessible.name: "switch"
    Accessible.onPressAction: root._toggle()

    function _toggle() {
        root.checked = !root.checked
        Audio.play("click_press")
        root.toggled(root.checked)
    }

    Rectangle {
        anchors.fill: parent
        radius: height / 2
        color: root.checked ? Theme.alpha(Theme.accentDeep, 0.95) : Theme.panelDeep
        border.color: root.checked ? Theme.accent : Theme.alpha(Theme.text, 0.28)
        border.width: 1
        Behavior on color {
            enabled: Theme.motion
            ColorAnimation { duration: Theme.durFast }
        }
    }
    Rectangle {
        width: 16; height: 16
        radius: width / 2
        y: (root.height - height) / 2
        x: root.checked ? root.width - width - 4 : 4
        color: root.checked ? Theme.highlight : Theme.textDim
        Behavior on x {
            enabled: Theme.motion
            NumberAnimation { duration: Theme.durBase; easing.type: Easing.OutCubic }
        }
    }
    Rectangle {
        anchors.fill: parent
        anchors.margins: -3
        radius: height / 2 + 3
        color: "transparent"
        border.color: Theme.highlight
        border.width: 2
        visible: root.activeFocus
    }
    MouseArea {
        anchors.fill: parent
        cursorShape: Qt.PointingHandCursor
        onClicked: root._toggle()
    }
    Keys.onSpacePressed: root._toggle()
    Keys.onReturnPressed: root._toggle()
}
