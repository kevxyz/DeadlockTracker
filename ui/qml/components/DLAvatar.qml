import QtQuick
import "../theme"

// Avatar circular de Steam: la foto se sirve ya recortada en circulo (image provider)
// y aqui solo se pinta con el anillo del equipo alrededor.
Item {
    id: root
    property string source: ""
    property color ringColor: Theme.accent
    property real ringWidth: 1.6
    property real size: 32
    property color placeholderTint: Theme.textDim

    implicitWidth: size
    implicitHeight: size

    Rectangle {
        anchors.fill: parent
        radius: width / 2
        color: Theme.panelDeep
        border.color: root.ringColor
        border.width: root.ringWidth
    }
    DLIcon {
        visible: avatar.status !== Image.Ready
        anchors.centerIn: parent
        name: "user"
        size: Math.round(root.size * 0.45)
        tint: root.placeholderTint
    }
    Image {
        id: avatar
        anchors.fill: parent
        anchors.margins: Math.round(root.ringWidth) + 1
        source: root.source !== "" ? "image://dlavatar/" + encodeURIComponent(root.source) : ""
        fillMode: Image.PreserveAspectFit
        asynchronous: true
        cache: true
        smooth: true
        visible: status === Image.Ready
    }
}
