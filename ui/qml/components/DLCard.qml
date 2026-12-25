import QtQuick
import Deadlock 1.0
import "../theme"

// Tarjeta con superficie suave (radio pequeno y borde fino) y estado activo/hover.
Item {
    id: root
    default property alias content: inner.data
    property bool active: false
    property bool interactive: false
    property real pad: 20
    property real cut: 20        // se conserva por compatibilidad; ya no se usa
    property real radius: Theme.radiusLg
    property color fillTop: Theme.panel
    property color fillBottom: Theme.panelDeep
    signal clicked()

    implicitWidth: 240
    implicitHeight: 120

    DLSurface {
        anchors.fill: parent
        corner: root.radius
        fillTop: root.fillTop
        fillBottom: root.fillBottom
        highlighted: root.active || (root.interactive && hover.hovered)
    }
    Item {
        id: inner
        anchors.fill: parent
        anchors.margins: root.pad
    }
    HoverHandler {
        id: hover
        enabled: root.interactive
        onHoveredChanged: if (hovered && root.interactive) Audio.play("hover_card")
    }
    MouseArea {
        anchors.fill: parent
        enabled: root.interactive
        cursorShape: Qt.PointingHandCursor
        onClicked: {
            Audio.play("click")
            root.clicked()
        }
    }
}
