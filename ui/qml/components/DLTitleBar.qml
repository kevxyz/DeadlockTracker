import QtQuick
import Deadlock 1.0
import QtQuick.Window
import "../theme"

// Barra de titulo propia: numero de seccion, arrastre nativo, sync y botones de ventana.
Item {
    id: root
    property string sectionIndex: "01"
    property string sectionTitle: ""
    property bool maximized: false
    property bool sidebarCollapsed: false
    signal toggleSidebarRequested()
    signal minimizeRequested()
    signal toggleMaximizeRequested()
    signal closeRequested()

    height: Theme.titleBarH

    // zona de arrastre (debajo de los botones)
    MouseArea {
        anchors.fill: parent
        acceptedButtons: Qt.LeftButton
        onPressed: (mouse) => {
            if (mouse.button !== Qt.LeftButton) return
            // arrastrar una ventana maximizada la restaura, como en Windows
            if (root.maximized) root.toggleMaximizeRequested()
            if (Window.window) Window.window.startSystemMove()
        }
        onDoubleClicked: root.toggleMaximizeRequested()
    }

    // boton de menu lateral (contraer / expandir)
    Item {
        id: sideBtn
        x: 10
        width: 28; height: 28
        anchors.verticalCenter: parent.verticalCenter

        Rectangle {
            anchors.fill: parent
            radius: Theme.radiusSm
            color: sideMouse.containsMouse ? Theme.bg2 : "transparent"
            Behavior on color {
                enabled: Theme.motion
                ColorAnimation { duration: Theme.durFast }
            }
        }
        DLIcon {
            anchors.centerIn: parent
            name: root.sidebarCollapsed ? "chevron-right" : "chevron-left"
            size: 15
            tint: sideMouse.containsMouse ? Theme.highlight : Theme.textDim
        }
        Rectangle {
            anchors.fill: parent
            anchors.margins: -2
            radius: Theme.radiusSm + 2
            color: "transparent"
            border.color: Theme.highlight
            border.width: 2
            visible: sideBtn.activeFocus
        }
        activeFocusOnTab: true
        Accessible.role: Accessible.Button
        Accessible.name: root.sidebarCollapsed ? qsTr("Expandir menú") : qsTr("Contraer menú")
        Accessible.onPressAction: root.toggleSidebarRequested()
        MouseArea {
            id: sideMouse
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: root.toggleSidebarRequested()
        }
        Keys.onReturnPressed: root.toggleSidebarRequested()
        Keys.onSpacePressed: root.toggleSidebarRequested()
    }

    Row {
        x: 48
        anchors.verticalCenter: parent.verticalCenter
        spacing: 10
        Text {
            text: root.sectionIndex
            color: Theme.accent
            font.family: Theme.fNum
            font.weight: Font.Bold
            font.pixelSize: 13
            font.letterSpacing: 1.4
            anchors.verticalCenter: parent.verticalCenter
        }
        Rectangle {
            width: 1; height: 13
            color: Theme.alpha(Theme.brass, 0.7)
            anchors.verticalCenter: parent.verticalCenter
        }
        Text {
            text: qsTr(root.sectionTitle).toUpperCase()
            color: Theme.text
            font.family: Theme.fDisplay
            font.pixelSize: 15
            font.letterSpacing: 2.6
            anchors.verticalCenter: parent.verticalCenter
        }
    }

    // ---------------------------------------------------- estado de sincronizacion
    Row {
        anchors.right: winButtons.left
        anchors.rightMargin: 14
        anchors.verticalCenter: parent.verticalCenter
        spacing: 8

        Item {
            width: 12; height: 12
            anchors.verticalCenter: parent.verticalCenter
            Rectangle {
                anchors.centerIn: parent
                width: 7; height: 7; rotation: 45
                color: App.offline ? Theme.lossLight : (App.syncing ? Theme.highlight : Theme.accent)
                SequentialAnimation on opacity {
                    running: App.syncing && Theme.motion
                    loops: Animation.Infinite
                    NumberAnimation { from: 1.0; to: 0.25; duration: 420; easing.type: Easing.InOutQuad }
                    NumberAnimation { from: 0.25; to: 1.0; duration: 420; easing.type: Easing.InOutQuad }
                }
            }
        }
        Text {
            id: statusText
            anchors.verticalCenter: parent.verticalCenter
            text: App.syncStatus
            color: App.offline ? Theme.lossLight : Theme.textDim
            font.family: Theme.fBody
            font.pixelSize: Theme.fsSmall
            font.letterSpacing: 0.3
        }
        Item {
            id: refreshBtn
            width: 28; height: 28
            anchors.verticalCenter: parent.verticalCenter
            Rectangle {
                anchors.fill: parent
                radius: Theme.radiusSm
                color: refreshMouse.containsMouse ? Theme.bg2 : "transparent"
                Behavior on color {
                    enabled: Theme.motion
                    ColorAnimation { duration: Theme.durFast }
                }
            }
            DLIcon {
                anchors.centerIn: parent
                name: "refresh"
                size: 15
                tint: refreshMouse.containsMouse ? Theme.highlight : (App.offline ? Theme.lossLight : Theme.accent)
                RotationAnimator on rotation {
                    from: 0; to: 360
                    duration: 900
                    loops: Animation.Infinite
                    running: App.syncing && Theme.motion
                }
            }
            Rectangle {
                anchors.fill: parent
                anchors.margins: -2
                color: "transparent"
                border.color: Theme.highlight
                border.width: 2
                visible: refreshBtn.activeFocus
            }
            activeFocusOnTab: true
            Accessible.role: Accessible.Button
            Accessible.name: qsTr("Sincronizar ahora")
            Accessible.onPressAction: App.syncNow()
            MouseArea {
                id: refreshMouse
                anchors.fill: parent
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                onClicked: App.syncNow()
            }
            Keys.onReturnPressed: App.syncNow()
            Keys.onSpacePressed: App.syncNow()
        }
    }

    // ---------------------------------------------------- botones de ventana
    Row {
        id: winButtons
        anchors.right: parent.right
        anchors.top: parent.top
        height: parent.height

        Repeater {
            model: [
                { icon: "minimize", action: "min", tip: qsTr("Minimizar"), danger: false },
                { icon: root.maximized ? "restore" : "maximize", action: "max", tip: root.maximized ? qsTr("Restaurar") : qsTr("Maximizar"), danger: false },
                { icon: "close", action: "close", tip: qsTr("Cerrar"), danger: true }
            ]
            Item {
                id: winBtn
                width: 44
                height: Theme.titleBarH
                readonly property bool hovered: btnMouse.containsMouse
                Rectangle {
                    anchors.fill: parent
                    color: root_hovered_color(modelData.danger, winBtn.hovered)
                    Behavior on color {
                        enabled: Theme.motion
                        ColorAnimation { duration: Theme.durFast }
                    }
                }
                Rectangle {
                    anchors.fill: parent
                    anchors.margins: 2
                    color: "transparent"
                    border.color: Theme.highlight
                    border.width: 2
                    visible: winBtn.activeFocus
                }
                DLIcon {
                    anchors.centerIn: parent
                    name: modelData.icon
                    size: 14
                    tint: winBtn.hovered ? (modelData.danger ? Theme.text : Theme.highlight) : Theme.textDim
                }
                MouseArea {
                    id: btnMouse
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: root.triggerAction(modelData.action)
                }
                activeFocusOnTab: true
                Accessible.role: Accessible.Button
                Accessible.name: modelData.tip
                Accessible.onPressAction: root.triggerAction(modelData.action)
                Keys.onReturnPressed: root.triggerAction(modelData.action)
                Keys.onSpacePressed: root.triggerAction(modelData.action)
            }
        }
    }

    function triggerAction(action) {
        if (action === "min") root.minimizeRequested()
        else if (action === "max") root.toggleMaximizeRequested()
        else root.closeRequested()
    }

    function root_hovered_color(danger, hovered) {
        if (!hovered) return "transparent"
        return danger ? Theme.loss : Theme.bg2
    }

    // hairline inferior
    Rectangle {
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        height: 1
        color: Theme.alpha(Theme.brass, 0.35)
    }
}
