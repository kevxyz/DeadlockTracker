import QtQuick
import "../theme"

// Anillo de progreso por marcas radiales (sin Canvas): valor 0..1, texto central y subtitulo.
Item {
    id: root
    property real value: 0
    property real size: 64
    property color color: Theme.accent
    property color track: Theme.alpha(Theme.text, 0.14)
    property string label: ""
    property string sub: ""
    property int labelSize: 20
    property int subSize: 11
    property int tickCount: 28
    property bool showCore: true

    implicitWidth: size
    implicitHeight: size

    Rectangle {
        visible: root.showCore
        anchors.fill: parent
        radius: width / 2
        color: Theme.alpha(Theme.bg0, 0.55)
        border.width: 1
        border.color: Theme.alpha(root.color, 0.28)
    }

    Repeater {
        model: root.tickCount
        Rectangle {
            readonly property bool active: index < Math.round(Math.max(0, Math.min(1, root.value)) * root.tickCount)
            x: root.size / 2 - width / 2
            y: root.showCore ? 2 : 0
            width: 2
            height: root.showCore ? 6 : 7
            radius: 1
            color: active ? root.color : root.track
            opacity: active ? 0.95 : 0.55
            transform: Rotation {
                origin.x: 1
                origin.y: root.showCore ? root.size / 2 - 2 : root.size / 2
                angle: index * (360 / root.tickCount)
            }
        }
    }

    Text {
        id: labelText
        visible: root.label !== ""
        anchors.centerIn: parent
        anchors.verticalCenterOffset: root.sub !== "" ? -5 : 0
        text: root.label
        color: root.color
        font.family: Theme.fNum
        font.weight: Font.Bold
        font.pixelSize: root.labelSize
    }
    Text {
        visible: root.sub !== ""
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.bottom: parent.bottom
        anchors.bottomMargin: root.showCore ? root.size * 0.17 : 0
        text: root.sub
        color: Theme.textDim
        font.family: Theme.fNum
        font.pixelSize: root.subSize
    }
}
