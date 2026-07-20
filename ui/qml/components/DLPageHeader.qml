import QtQuick
import "../theme"

// Cabecera de pantalla: numero de seccion, antetitulo, titulo en display grande y subtitulo.
// El contenido extra (filtros, totales) va en el slot `right`.
Item {
    id: root
    property string index: "01"
    property string kicker: ""
    property string title: ""
    property string subtitle: ""
    default property alias extra: rightBox.data
    height: 84

    Row {
        id: kickRow
        x: 0; y: 4
        spacing: 10
        Text {
            text: root.index
            color: Theme.accent
            font.family: Theme.fNum
            font.weight: Font.Bold
            font.pixelSize: 15
            font.letterSpacing: 1.4
            anchors.verticalCenter: parent.verticalCenter
        }
        Rectangle {
            width: 24; height: 1
            color: Theme.alpha(Theme.accent, 0.7)
            anchors.verticalCenter: parent.verticalCenter
        }
        Text {
            visible: root.kicker !== ""
            text: qsTr(root.kicker).toUpperCase()
            color: Theme.textDim
            font.family: Theme.fBody
            font.weight: Font.DemiBold
            font.pixelSize: 13
            font.letterSpacing: 2.6
            anchors.verticalCenter: parent.verticalCenter
        }
    }
    Text {
        id: titleText
        x: -2; y: 20
        text: qsTr(root.title).toUpperCase()
        color: Theme.text
        font.family: Theme.fDisplay
        font.pixelSize: Theme.fsH1
        font.letterSpacing: 2.4
        elide: Text.ElideRight
        width: Math.min(implicitWidth, root.width - rightBox.width - 24)
    }
    Text {
        visible: root.subtitle !== ""
        x: 0
        anchors.top: titleText.bottom
        anchors.topMargin: 0
        width: Math.min(implicitWidth, root.width - rightBox.width - 24)
        text: qsTr(root.subtitle)
        color: Theme.textDim
        font.family: Theme.fBody
        font.pixelSize: 15
        elide: Text.ElideRight
    }
    Row {
        id: rightBox
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        anchors.bottomMargin: 6
        spacing: 10
    }
}
