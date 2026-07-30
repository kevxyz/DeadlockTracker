import QtQuick
import "../theme"

// Campo de texto con superficie suave, icono opcional y boton para limpiar.
Item {
    id: root
    property alias text: input.text
    property string placeholder: ""
    property string icon: ""
    property bool clearable: true
    signal textEdited(string value)
    signal accepted()

    implicitHeight: Theme.controlH
    implicitWidth: 220
    activeFocusOnTab: true
    Accessible.name: root.placeholder

    DLSurface {
        anchors.fill: parent
        corner: 8
        showAccent: false
        highlighted: input.activeFocus
        fillTop: input.activeFocus ? Theme.bg2 : Theme.panelDeep
        fillBottom: input.activeFocus ? Theme.bg2 : Theme.panelDeep
        line: Theme.alpha(Theme.text, (mouse.containsMouse || input.activeFocus) ? 0.38 : 0.2)
    }
    DLIcon {
        id: lead
        visible: root.icon !== ""
        name: root.icon
        size: 14
        tint: input.activeFocus ? Theme.accent : Theme.textDim
        anchors.left: parent.left
        anchors.leftMargin: 11
        anchors.verticalCenter: parent.verticalCenter
    }
    TextInput {
        id: input
        anchors.left: lead.visible ? lead.right : parent.left
        anchors.leftMargin: lead.visible ? 8 : 12
        anchors.right: clearBtn.visible ? clearBtn.left : parent.right
        anchors.rightMargin: 10
        anchors.verticalCenter: parent.verticalCenter
        color: Theme.text
        selectionColor: Theme.accent
        selectedTextColor: Theme.bg0
        font.family: Theme.fBody
        font.pixelSize: 14
        clip: true
        selectByMouse: true
        activeFocusOnTab: false
        onTextEdited: root.textEdited(input.text)
        onAccepted: root.accepted()
        Keys.onEscapePressed: input.focus = false
    }
    Text {
        visible: input.text === ""
        anchors.left: input.left
        anchors.right: input.right
        anchors.verticalCenter: parent.verticalCenter
        text: root.placeholder
        color: Theme.textMute
        font.family: Theme.fBody
        font.pixelSize: 14
        elide: Text.ElideRight
    }
    Item {
        id: clearBtn
        visible: root.clearable && input.text !== ""
        width: 22; height: 22
        anchors.right: parent.right
        anchors.rightMargin: 6
        anchors.verticalCenter: parent.verticalCenter
        DLIcon { name: "close"; size: 11; tint: clearMouse.containsMouse ? Theme.highlight : Theme.textDim; anchors.centerIn: parent }
        MouseArea {
            id: clearMouse
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: {
                input.text = ""
                root.textEdited("")
                input.forceActiveFocus()
            }
        }
    }
    Rectangle {
        anchors.fill: parent
        anchors.margins: -3
        color: "transparent"
        border.color: Theme.highlight
        border.width: 2
        visible: input.activeFocus
    }
    MouseArea {
        id: mouse
        anchors.fill: parent
        hoverEnabled: true
        acceptedButtons: Qt.NoButton
    }
    TapHandler {
        onTapped: input.forceActiveFocus()
    }
}
