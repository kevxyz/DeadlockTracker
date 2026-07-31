import QtQuick
import "../theme"

// Aviso no bloqueante en la esquina superior derecha. Se va solo a los 4,2 s.
Item {
    id: root
    property string message: ""
    property string kind: "info"      // info | ok | error
    width: 420
    height: box.height
    opacity: 0
    visible: opacity > 0
    z: 100

    readonly property color tint: kind === "ok" ? Theme.win : kind === "error" ? Theme.loss : Theme.accent
    readonly property string iconName: kind === "ok" ? "check" : kind === "error" ? "alert" : "info"
    property real progress: 1
    property real slideX: 0

    function show(msg, k) {
        message = String(msg || "")
        kind = k || "info"
        opacity = 1
        slideX = Theme.motion ? 26 : 0
        slideAnim.restart()
        progress = 1
        progressAnim.restart()
        hideTimer.restart()
    }
    function dismiss() {
        opacity = 0
    }

    Behavior on opacity {
        enabled: Theme.motion
        NumberAnimation { duration: Theme.durBase; easing.type: Easing.OutCubic }
    }
    NumberAnimation {
        id: slideAnim
        target: root
        property: "slideX"
        from: 26
        to: 0
        duration: Theme.durBase
        easing.type: Easing.OutCubic
    }
    NumberAnimation {
        id: progressAnim
        target: root
        property: "progress"
        from: 1
        to: 0
        duration: 4200
    }
    transform: Translate { x: root.slideX }

    Item {
        id: box
        width: parent.width
        height: Math.max(50, toastText.paintedHeight + 28)

        DLSurface {
            anchors.fill: parent
            corner: 12
            fillTop: Theme.bg2
            fillBottom: Theme.panelDeep
            line: Theme.alpha(root.tint, 0.6)
            accent: root.tint
            showAccent: false
        }
        Rectangle {
            x: 0
            y: 0
            width: 3
            height: parent.height - 16
            color: root.tint
        }
        Rectangle {
            anchors.left: parent.left
            anchors.bottom: parent.bottom
            height: 2
            radius: 1
            color: root.tint
            opacity: 0.7
            width: parent.width * root.progress
        }
        DLIcon {
            id: toastIcon
            name: root.iconName
            size: 16
            tint: root.tint
            x: 20
            y: 17
        }
        Text {
            id: toastText
            anchors.left: toastIcon.right
            anchors.leftMargin: 10
            anchors.right: parent.right
            anchors.rightMargin: 16
            anchors.verticalCenter: parent.verticalCenter
            text: root.message
            color: Theme.text
            font.family: Theme.fBody
            font.pixelSize: 13
            wrapMode: Text.WrapAtWordBoundaryOrAnywhere
            maximumLineCount: 3
            elide: Text.ElideRight
            lineHeight: 1.2
        }
        MouseArea {
            anchors.fill: parent
            cursorShape: Qt.PointingHandCursor
            onClicked: root.dismiss()
        }
    }

    Timer {
        id: hideTimer
        interval: 4200
        repeat: false
        onTriggered: root.opacity = 0
    }
}
