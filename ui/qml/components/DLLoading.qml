import QtQuick
import "../theme"

// Indicador de carga: anillo con punto orbitando y rombo que late.
// Con "Reducir movimiento" o modo rendimiento se queda quieto (el texto sigue avisando).
Item {
    id: root
    property string label: ""
    property bool running: true
    property int markSize: 36
    property int fontSize: 14
    property color tint: Theme.accent
    readonly property bool showLabel: label !== ""

    width: markSize + (showLabel ? 12 + labelText.implicitWidth : 0)
    height: Math.max(markSize, showLabel ? labelText.implicitHeight : 0)
    Accessible.role: Accessible.ProgressBar
    Accessible.name: label !== "" ? label : "loading"

    Item {
        id: mark
        width: root.markSize
        height: root.markSize
        anchors.verticalCenter: parent.verticalCenter

        Rectangle {
            anchors.centerIn: parent
            width: root.markSize
            height: root.markSize
            radius: root.markSize / 2
            color: "transparent"
            border.color: Theme.alpha(root.tint, 0.24)
            border.width: 2
        }
        Item {
            id: orbit
            anchors.fill: parent
            RotationAnimator on rotation {
                from: 0
                to: 360
                duration: 1100
                loops: Animation.Infinite
                running: root.running && Theme.motion
            }
            Rectangle {
                width: Math.max(4, Math.round(root.markSize * 0.14))
                height: width
                radius: width / 2
                color: Theme.highlight
                anchors.horizontalCenter: parent.horizontalCenter
                y: 0
            }
            Rectangle {
                width: Math.max(3, Math.round(root.markSize * 0.10))
                height: width
                radius: width / 2
                color: Theme.alpha(root.tint, 0.55)
                anchors.horizontalCenter: parent.horizontalCenter
                y: Math.round(root.markSize / 2) - 1
            }
        }
        DLIcon {
            anchors.centerIn: parent
            name: Theme.emblem
            size: Math.max(10, Math.round(root.markSize * 0.44))
            tint: root.tint
            SequentialAnimation on scale {
                running: root.running && Theme.effects && Theme.motion
                loops: Animation.Infinite
                NumberAnimation { from: 0.78; to: 1.12; duration: 760; easing.type: Easing.InOutSine }
                NumberAnimation { from: 1.12; to: 0.78; duration: 760; easing.type: Easing.InOutSine }
            }
        }
    }
    Text {
        id: labelText
        visible: root.showLabel
        anchors.left: mark.right
        anchors.leftMargin: 12
        anchors.verticalCenter: parent.verticalCenter
        text: root.label
        color: Theme.textDim
        font.family: Theme.fBody
        font.pixelSize: root.fontSize
        elide: Text.ElideRight
    }
}
