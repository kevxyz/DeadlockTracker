import QtQuick
import QtQuick.Controls
import Deadlock 1.0
import "../theme"

// Selector desplegable angular con popup propio y teclado (flechas/Enter/Esc).
Item {
    id: root
    property var options: []
    property int currentIndex: 0
    property string placeholder: ""
    signal activated(int index)

    readonly property string currentText: (currentIndex >= 0 && currentIndex < options.length)
        ? String(options[currentIndex].label) : placeholder
    readonly property bool hovered: mouse.containsMouse
    readonly property int itemHeight: 36

    implicitHeight: Theme.controlH
    implicitWidth: 170
    activeFocusOnTab: true
    Accessible.role: Accessible.Button
    Accessible.name: currentText
    Accessible.onPressAction: root.toggle()

    function open() {
        if (!options || options.length === 0) return
        popup.open()
    }
    function toggle() {
        Audio.play("click_press")
        if (popup.opened) popup.close()
        else open()
    }
    function move(step) {
        if (options.length === 0) return
        var i = Math.max(0, Math.min(options.length - 1, currentIndex + step))
        if (i !== currentIndex) activated(i)
    }

    DLSurface {
        anchors.fill: parent
        corner: 8
        showAccent: false
        highlighted: popup.opened
        fillTop: (root.hovered || popup.opened) ? Theme.bg2 : Theme.panelDeep
        fillBottom: (root.hovered || popup.opened) ? Theme.bg2 : Theme.panelDeep
        line: Theme.alpha(Theme.text, (root.hovered || popup.opened) ? 0.38 : 0.2)
    }
    Text {
        anchors.left: parent.left
        anchors.leftMargin: 12
        anchors.right: chevron.left
        anchors.rightMargin: 4
        anchors.verticalCenter: parent.verticalCenter
        text: root.currentText
        color: Theme.text
        font.family: Theme.fBody
        font.pixelSize: 14
        font.weight: Font.Medium
        elide: Text.ElideRight
    }
    DLIcon {
        id: chevron
        name: "chevron-down"
        size: 13
        tint: root.hovered || popup.opened ? Theme.accent : Theme.textDim
        anchors.right: parent.right
        anchors.rightMargin: 10
        anchors.verticalCenter: parent.verticalCenter
        rotation: popup.opened ? 180 : 0
        Behavior on rotation {
            enabled: Theme.motion
            NumberAnimation { duration: Theme.durFast; easing.type: Easing.OutCubic }
        }
    }
    Rectangle {
        anchors.fill: parent
        anchors.margins: -3
        radius: 11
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
        onClicked: root.toggle()
    }
    Keys.onSpacePressed: root.toggle()
    Keys.onReturnPressed: if (popup.opened) popup.close(); else root.open()
    Keys.onEscapePressed: popup.close()
    Keys.onUpPressed: root.move(-1)
    Keys.onDownPressed: root.move(1)

    Popup {
        id: popup
        parent: root
        x: 0
        y: root.height + 5
        width: Math.max(root.width, 190)
        height: Math.min(root.itemHeight * Math.max(1, root.options.length), 300) + 12
        padding: 6
        focus: false
        closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutsideParent
        enter: Transition {
            NumberAnimation { property: "opacity"; from: 0; to: 1; duration: Theme.motion ? Theme.durFast : 0; easing.type: Easing.OutCubic }
        }
        exit: Transition {
            NumberAnimation { property: "opacity"; from: 1; to: 0; duration: Theme.motion ? Theme.durFast : 0 }
        }
        background: Item {
            DLSurface {
                anchors.fill: parent
                corner: Theme.radius
                fillTop: Theme.bg2
                fillBottom: Theme.panelDeep
                highlighted: true
                showAccent: false
            }
        }
        contentItem: ListView {
            id: list
            clip: true
            boundsBehavior: Flickable.StopAtBounds
            model: root.options
            reuseItems: true
            delegate: Item {
                width: list.width
                height: root.itemHeight
                readonly property bool hovered: itemMouse.containsMouse
                Rectangle {
                    anchors.fill: parent
                    color: index === root.currentIndex ? Theme.alpha(Theme.accent, 0.16)
                         : (hovered ? Theme.bg3 : "transparent")
                }
                Rectangle {
                    visible: index === root.currentIndex || hovered
                    width: 2; height: parent.height - 10
                    anchors.verticalCenter: parent.verticalCenter
                    color: index === root.currentIndex ? Theme.highlight : Theme.alpha(Theme.accent, 0.5)
                }
                Text {
                    anchors.left: parent.left
                    anchors.leftMargin: 12
                    anchors.right: parent.right
                    anchors.rightMargin: 8
                    anchors.verticalCenter: parent.verticalCenter
                    text: modelData && modelData.label !== undefined ? modelData.label : ""
                    color: index === root.currentIndex ? Theme.highlight : Theme.text
                    font.family: Theme.fBody
                    font.pixelSize: 13
                    elide: Text.ElideRight
                }
                MouseArea {
                    id: itemMouse
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: {
                        Audio.play("click_press")
                        root.activated(index)
                        popup.close()
                    }
                }
            }
        }
    }
}
