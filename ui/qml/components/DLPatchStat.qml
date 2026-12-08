import QtQuick
import "../theme"

// Pastilla de resumen de un parche: icono de direccion, numero y etiqueta corta.
Item {
    id: root
    property string icon: "spark"
    property string label: ""
    property int value: 0
    property color tint: Theme.textDim

    implicitWidth: chip.implicitWidth + 22
    implicitHeight: 30

    Rectangle {
        anchors.fill: parent
        radius: 15
        color: Theme.alpha(root.tint, 0.12)
        border.color: Theme.alpha(root.tint, 0.38)
        border.width: 1
    }
    Row {
        id: chip
        anchors.centerIn: parent
        spacing: 7
        DLIcon {
            name: root.icon
            size: 14
            tint: root.tint
            anchors.verticalCenter: parent.verticalCenter
        }
        Text {
            text: String(root.value)
            color: root.tint
            font.family: Theme.fNum
            font.weight: Font.Bold
            font.pixelSize: 18
            anchors.verticalCenter: parent.verticalCenter
        }
        Text {
            text: root.label
            color: Theme.textDim
            font.family: Theme.fBody
            font.weight: Font.DemiBold
            font.pixelSize: 13
            font.letterSpacing: 0.6
            anchors.verticalCenter: parent.verticalCenter
        }
    }
}
