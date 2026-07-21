import QtQuick
import "../theme"

// Panel: superficie suave + cabecera con titulo en versalitas y doble filete.
Item {
    id: root
    property string title: ""
    property string subtitle: ""
    property string icon: ""
    property bool active: false
    property real pad: 20
    property real cut: 22        // se conserva por compatibilidad; ya no se usa
    property real radius: Theme.radiusLg
    default property alias content: body.data

    implicitWidth: 320
    implicitHeight: 200

    DLSurface {
        anchors.fill: parent
        corner: root.radius
        highlighted: root.active
        showAccent: false
    }

    Item {
        id: header
        visible: root.title !== ""
        x: root.pad
        y: root.pad - 4
        width: parent.width - root.pad * 2
        height: 44

        Item {
            id: tick
            width: 3; height: 30
            anchors.verticalCenter: parent.verticalCenter
            Rectangle { width: 3; height: 18; color: Theme.accent }
            Rectangle { y: 22; width: 3; height: 6; color: Theme.alpha(Theme.accent, 0.4) }
        }
        Text {
            id: headTitle
            text: qsTr(root.title).toUpperCase()
            color: Theme.text
            font.family: Theme.fDisplay
            font.pixelSize: 20
            font.letterSpacing: 1.8
            anchors.left: tick.right
            anchors.leftMargin: 11
            anchors.top: parent.top
            anchors.topMargin: 1
            elide: Text.ElideRight
            width: Math.min(implicitWidth, parent.width - 46)
        }
        Text {
            id: headSub
            visible: root.subtitle !== ""
            text: qsTr(root.subtitle)
            color: Theme.textDim
            font.family: Theme.fBody
            font.pixelSize: Theme.fsSmall
            anchors.left: headTitle.left
            anchors.top: headTitle.bottom
            anchors.topMargin: 1
            elide: Text.ElideRight
            width: parent.width - 36
        }
        DLIcon {
            visible: root.icon !== ""
            name: root.icon
            size: 16
            tint: Theme.accent
            anchors.right: parent.right
            anchors.top: parent.top
            anchors.topMargin: 4
            opacity: 0.85
        }
        // doble filete: linea completa + segmento de acento
        Rectangle {
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.bottom: parent.bottom
            height: 1
            color: Theme.alpha(Theme.brass, 0.42)
        }
        Rectangle {
            anchors.left: parent.left
            anchors.bottom: parent.bottom
            width: 38
            height: 1
            color: Theme.accent
        }
    }

    Item {
        id: body
        x: root.pad
        y: header.visible ? header.y + header.height + 14 : root.pad
        width: parent.width - root.pad * 2
        height: parent.height - y - root.pad
    }
}
