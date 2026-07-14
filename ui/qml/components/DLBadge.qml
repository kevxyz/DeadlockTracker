import QtQuick
import "../theme"

// Insignia de resultado (V / D): bloque angular con tinte semantico.
Item {
    id: root
    property string label: ""
    property color tint: Theme.accent
    property bool solid: false
    property int fontSize: 16

    implicitWidth: 30
    implicitHeight: 26

    Rectangle {
        anchors.fill: parent
        color: root.solid ? root.tint : Theme.alpha(root.tint, 0.16)
    }
    Rectangle {
        anchors.left: parent.left
        anchors.top: parent.top
        anchors.bottom: parent.bottom
        width: 2
        color: root.tint
    }
    Text {
        anchors.centerIn: parent
        text: root.label
        color: root.solid ? Theme.bg0 : root.tint
        font.family: Theme.fNum
        font.weight: Font.Bold
        font.pixelSize: root.fontSize
    }
}
