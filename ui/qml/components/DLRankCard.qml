import QtQuick
import Deadlock 1.0
import "../theme"

// Tarjeta de rango actual: emblema animado, nombre del rango y progreso al siguiente subrango.
Item {
    id: root
    property var info: App.rank
    readonly property bool ready: info && info.badge !== undefined
    readonly property bool ranked: ready && info.hasRank === true
    readonly property color tint: ready && info.color ? info.color : Theme.accent
    property real barRatio: 0

    implicitHeight: 116
    clip: true

    onReadyChanged: Qt.callLater(root._kick)
    onInfoChanged: Qt.callLater(root._kick)
    Component.onCompleted: _kick()

    function _kick() {
        emblemAnim.restart()
        if (root.ranked) {
            barAnim.from = 0
            barAnim.to = root.info.progress ? root.info.progress.ratio : 0
            barAnim.restart()
        } else {
            barRatio = 0
        }
        shine.restart()
    }

    DLSurface {
        anchors.fill: parent
        corner: 16
        fillTop: Theme.alpha(Theme.bg2, 0.96)
        fillBottom: Theme.panelDeep
        line: Theme.alpha(root.tint, root.ranked ? 0.5 : 0.2)
        accent: root.tint
        showAccent: true
    }
    // tinte diagonal del color del rango
    Rectangle {
        visible: Theme.effects && root.ranked
        x: parent.width - 300; y: -90
        width: 130; height: parent.height + 180
        rotation: 24
        color: Theme.alpha(root.tint, 0.13)
    }

    // ---------------------------------------------------------- emblema
    Item {
        id: emblemBox
        x: 26
        anchors.verticalCenter: parent.verticalCenter
        width: 86; height: 86

        // halo que respira
        Rectangle {
            visible: Theme.effects && root.ranked
            anchors.centerIn: parent
            width: 110; height: 110
            radius: width / 2
            color: "transparent"
            border.color: Theme.alpha(root.tint, 0.35)
            border.width: 2
            SequentialAnimation on scale {
                running: Theme.motion && root.ranked && root.visible
                loops: Animation.Infinite
                NumberAnimation { from: 0.86; to: 1.08; duration: 1700; easing.type: Easing.InOutQuad }
                NumberAnimation { from: 1.08; to: 0.86; duration: 1700; easing.type: Easing.InOutQuad }
            }
            SequentialAnimation on opacity {
                running: Theme.motion && root.ranked && root.visible
                loops: Animation.Infinite
                NumberAnimation { from: 0.65; to: 0.12; duration: 1700; easing.type: Easing.InOutQuad }
                NumberAnimation { from: 0.12; to: 0.65; duration: 1700; easing.type: Easing.InOutQuad }
            }
        }
        // resplandor suave
        Rectangle {
            visible: Theme.effects && root.ranked
            anchors.centerIn: parent
            width: 86; height: 86
            radius: width / 2
            color: Theme.alpha(root.tint, 0.16)
        }
        Image {
            id: emblem
            anchors.fill: parent
            anchors.margins: 2
            source: root.ready && root.info.image ? root.info.image : ""
            sourceSize.width: 172
            sourceSize.height: 172
            fillMode: Image.PreserveAspectFit
            asynchronous: true
            cache: true
            smooth: true
            visible: status === Image.Ready
        }
        DLIcon {
            visible: !emblem.visible
            anchors.centerIn: parent
            name: root.ready ? "shield" : "clock"
            size: 40
            tint: root.ready ? Theme.mix(root.tint, Theme.text, 0.2) : Theme.textMute
        }
        // brillo que barre el emblema
        Rectangle {
            id: shimmer
            visible: Theme.effects && root.ranked && emblem.visible
            width: 18; height: 120
            x: emblemBox.x - 30
            anchors.verticalCenter: parent.verticalCenter
            rotation: 24
            color: Theme.alpha(Theme.highlight, 0.22)
        }
        transform: Scale {
            id: emblemScale
            origin.x: emblemBox.width / 2
            origin.y: emblemBox.height / 2
            xScale: 0.86; yScale: 0.86
        }
        opacity: 0.0
    }
    ParallelAnimation {
        id: emblemAnim
        NumberAnimation { target: emblemBox; property: "opacity"; from: 0; to: 1; duration: Theme.durSlow; easing.type: Easing.OutCubic }
        NumberAnimation { target: emblemScale; property: "xScale"; from: 0.86; to: 1; duration: Theme.durSlow; easing.type: Easing.OutCubic }
        NumberAnimation { target: emblemScale; property: "yScale"; from: 0.86; to: 1; duration: Theme.durSlow; easing.type: Easing.OutCubic }
    }
    SequentialAnimation {
        id: shine
        running: false
        PauseAnimation { duration: 1400 }
        NumberAnimation {
            target: shimmer; property: "x"
            from: emblemBox.x - 24; to: emblemBox.x + 96
            duration: 760; easing.type: Easing.InOutQuad
        }
        PauseAnimation { duration: 2600 }
        ScriptAction { script: if (Theme.motion && root.ranked && root.visible) shine.restart() }
    }

    // ---------------------------------------------------------- textos + progreso
    Item {
        id: textBox
        anchors.left: emblemBox.right
        anchors.leftMargin: 22
        anchors.right: deltaBox.left
        anchors.rightMargin: 20
        anchors.verticalCenter: parent.verticalCenter
        height: 88

        Text {
            id: kicker
            y: 0
            text: qsTr("Rango actual").toUpperCase()
            color: Theme.textDim
            font.family: Theme.fBody
            font.weight: Font.DemiBold
            font.pixelSize: 13
            font.letterSpacing: 2.6
        }
        Text {
            id: rankName
            y: 18
            width: parent.width
            text: root.ready
                ? String(root.info.name || "—").toUpperCase()
                : qsTr("Cargando rango…").toUpperCase()
            color: root.ranked ? Theme.mix(root.tint, Theme.highlight, 0.35) : Theme.textDim
            font.family: Theme.fDisplay
            font.pixelSize: 30
            font.letterSpacing: 1.8
            elide: Text.ElideRight
        }
        // barra de progreso al siguiente subrango
        Item {
            id: bar
            visible: root.ranked
            y: 58
            width: parent.width
            height: 10
            Rectangle {
                x: 0; y: 3
                width: parent.width; height: 4
                color: Theme.alpha(Theme.bg0, 0.9)
                border.color: Theme.alpha(Theme.brass, 0.28)
                border.width: 1
            }
            Rectangle {
                x: 1; y: 4
                width: Math.max(3, (bar.width - 2) * root.barRatio)
                height: 4
                color: root.tint
                opacity: 0.92
            }
            NumberAnimation {
                id: barAnim
                target: root
                property: "barRatio"
                duration: 700
                easing.type: Easing.OutCubic
            }
        }
        Text {
            y: 68
            width: parent.width
            text: root.ready && root.info.progress ? String(root.info.progress.text || "") : ""
            color: Theme.textDim
            font.family: Theme.fNum
            font.pixelSize: 14
            font.letterSpacing: 0.3
            visible: root.ranked
            elide: Text.ElideRight
        }
        Text {
            y: 58
            width: parent.width
            text: root.ready ? qsTr("Sin rango clasificatorio todavía") : ""
            color: Theme.textDim
            font.family: Theme.fBody
            font.pixelSize: 14
            visible: root.ready && !root.ranked
            elide: Text.ElideRight
        }
    }

    // ---------------------------------------------------------- ultima variacion
    Column {
        id: deltaBox
        anchors.right: parent.right
        anchors.rightMargin: 26
        anchors.verticalCenter: parent.verticalCenter
        spacing: 0
        visible: root.ranked

        Text {
            anchors.right: parent.right
            text: {
                var d = root.info.lastDelta
                if (d === undefined || d === null) return "—"
                return (d > 0 ? "+" : "") + d
            }
            color: {
                var d = root.info.lastDelta
                if (d === undefined || d === null || d === 0) return Theme.textDim
                return d > 0 ? Theme.winLight : Theme.lossLight
            }
            font.family: Theme.fNum
            font.weight: Font.Bold
            font.pixelSize: 34
        }
        Text {
            anchors.right: parent.right
            text: qsTr("última clasificatoria").toUpperCase()
            color: Theme.textMute
            font.family: Theme.fBody
            font.weight: Font.DemiBold
            font.pixelSize: 13
            font.letterSpacing: 1.5
        }
    }
}
