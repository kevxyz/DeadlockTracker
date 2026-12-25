import QtQuick
import QtQuick.Controls
import Deadlock 1.0
import "../theme"

// Item de navegacion lateral: numero de seccion, icono, etiqueta y barra de acento.
// En modo colapsado muestra solo el icono y un tooltip con el nombre.
Item {
    id: root
    property string text: ""
    property string icon: ""
    property string hint: ""
    property int order: 0
    property bool active: false
    property bool collapsed: false
    signal clicked()

    implicitHeight: Theme.rowH
    activeFocusOnTab: true
    Accessible.role: Accessible.Button
    Accessible.name: text
    Accessible.onPressAction: root.clicked()

    readonly property bool hovered: mouse.containsMouse

    ToolTip.visible: root.collapsed && root.hovered
    ToolTip.text: qsTr(root.text)
    ToolTip.delay: 300

    Rectangle {
        anchors.fill: parent
        radius: Theme.radiusSm
        color: root.active ? Theme.alpha(Theme.accentDeep, 0.45) : (root.hovered ? Theme.alpha(Theme.bg2, 0.85) : "transparent")
        Behavior on color {
            enabled: Theme.motion
            ColorAnimation { duration: Theme.durFast }
        }
    }
    Rectangle {
        visible: root.active
        x: 0
        anchors.verticalCenter: parent.verticalCenter
        width: 3
        height: parent.height - 14
        radius: 1.5
        color: Theme.accent
    }
    Text {
        visible: !root.collapsed
        x: 14
        anchors.verticalCenter: parent.verticalCenter
        text: ("0" + (root.order + 1)).slice(-2)
        color: root.active ? Theme.accent : Theme.textMute
        font.family: Theme.fNum
        font.weight: Font.DemiBold
        font.pixelSize: 13
        font.letterSpacing: 1.0
    }
    DLIcon {
        id: icon
        name: root.icon
        size: root.collapsed ? 20 : 17
        tint: root.active ? Theme.highlight : (root.hovered ? Theme.text : Theme.textDim)
        x: root.collapsed ? Math.round((root.width - size) / 2) : 38
        anchors.verticalCenter: parent.verticalCenter
    }
    Text {
        visible: !root.collapsed
        anchors.left: icon.right
        anchors.leftMargin: 12
        anchors.right: hint.left
        anchors.rightMargin: 6
        anchors.verticalCenter: parent.verticalCenter
        text: qsTr(root.text).toUpperCase()
        color: root.active ? Theme.highlight : (root.hovered ? Theme.text : Theme.textDim)
        font.family: Theme.fBody
        font.weight: root.active ? Font.Bold : Font.DemiBold
        font.pixelSize: 15
        font.letterSpacing: 1.6
        elide: Text.ElideRight
    }
    Text {
        id: hint
        visible: !root.collapsed
        anchors.right: parent.right
        anchors.rightMargin: 12
        anchors.verticalCenter: parent.verticalCenter
        text: root.hint
        color: root.active ? Theme.accent : Theme.textMute
        font.family: Theme.fNum
        font.pixelSize: 13
        font.letterSpacing: 0.4
    }
    Rectangle {
        anchors.fill: parent
        anchors.margins: -2
        radius: Theme.radiusSm + 2
        color: "transparent"
        border.color: Theme.highlight
        border.width: 2
        visible: root.activeFocus
    }
    MouseArea {
        id: mouse
        anchors.fill: parent
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        onEntered: Audio.play("hover")
        onClicked: root.clicked()
    }
    Keys.onReturnPressed: root.clicked()
    Keys.onSpacePressed: root.clicked()
}
