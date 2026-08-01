import QtQuick
import "../theme"

// Mapa de calor dia (Lun..Dom) x hora (0..23). Un solo MouseArea calcula la celda bajo el cursor.
Item {
    id: root
    property var cells: []                 // 168 celdas [{day, hour, games, wins, winRate}]
    property color tint: Theme.win

    readonly property int leftW: 34
    readonly property int topH: 18
    readonly property int gap: 3
    readonly property real cellW: Math.max(6, (width - leftW - 23 * gap) / 24)
    readonly property real cellH: 18
    readonly property int maxGames: {
        var m = 1
        for (var i = 0; i < cells.length; i++) if (cells[i].games > m) m = cells[i].games
        return m
    }
    readonly property var dayNames: [qsTr("Lun"), qsTr("Mar"), qsTr("Mié"), qsTr("Jue"), qsTr("Vie"), qsTr("Sáb"), qsTr("Dom")]
    property int hoverDay: -1
    property int hoverHour: -1
    property real _reveal: 1

    onCellsChanged: {
        if (Theme.motion && cells.length > 0) {
            _reveal = 0
            revealAnim.restart()
        } else {
            _reveal = 1
        }
    }
    NumberAnimation {
        id: revealAnim
        target: root
        property: "_reveal"
        from: 0
        to: 1
        duration: Theme.durReveal
        easing.type: Easing.OutCubic
    }

    implicitHeight: topH + 7 * cellH + 6 * gap

    // etiquetas de horas
    Repeater {
        model: 8
        Text {
            x: root.leftW + (index * 3) * (root.cellW + root.gap)
            y: 0
            height: root.topH - 4
            verticalAlignment: Text.AlignVCenter
            text: (index * 3) + "h"
            color: Theme.textMute
            font.family: Theme.fNum
            font.pixelSize: 12
        }
    }
    // etiquetas de dias
    Repeater {
        model: 7
        Text {
            x: 0
            y: root.topH + index * (root.cellH + root.gap)
            width: root.leftW - 6
            height: root.cellH
            horizontalAlignment: Text.AlignRight
            verticalAlignment: Text.AlignVCenter
            text: root.dayNames[index]
            color: Theme.textDim
            font.family: Theme.fBody
            font.pixelSize: 12
        }
    }
    // celdas
    Item {
        x: root.leftW
        y: root.topH
        width: parent.width - root.leftW
        height: 7 * root.cellH + 6 * root.gap
        Repeater {
            model: root.cells
            Rectangle {
                readonly property int day: modelData.day
                readonly property int hour: modelData.hour
                readonly property int games: modelData.games
                readonly property bool hot: root.hoverDay === day && root.hoverHour === hour
                x: hour * (root.cellW + root.gap)
                y: day * (root.cellH + root.gap)
                width: root.cellW
                height: root.cellH
                opacity: 0.25 + 0.75 * root._reveal
                color: games === 0
                    ? Theme.alpha(Theme.panelDeep, 0.9)
                    : Theme.mix(Theme.bg3, root.tint, 0.22 + 0.78 * (games / root.maxGames))
                border.color: hot ? Theme.highlight : "transparent"
                border.width: 1
                Behavior on color {
                    enabled: Theme.motion
                    ColorAnimation { duration: Theme.durFast }
                }
            }
        }
        MouseArea {
            anchors.fill: parent
            hoverEnabled: true
            acceptedButtons: Qt.NoButton
            onPositionChanged: (mouse) => {
                var h = Math.floor(mouse.x / (root.cellW + root.gap))
                var d = Math.floor(mouse.y / (root.cellH + root.gap))
                if (h >= 0 && h < 24 && d >= 0 && d < 7) {
                    root.hoverHour = h
                    root.hoverDay = d
                } else {
                    root.hoverHour = -1
                    root.hoverDay = -1
                }
            }
            onExited: { root.hoverHour = -1; root.hoverDay = -1 }
        }
    }

    // tooltip
    Rectangle {
        id: tip
        visible: root.hoverDay >= 0 && root.hoverHour >= 0
        readonly property var cell: (root.hoverDay >= 0 && root.hoverHour >= 0 && root.cells.length === 168)
            ? root.cells[root.hoverDay * 24 + root.hoverHour] : null
        width: tipText.implicitWidth + 16
        height: 24
        color: Theme.panelDeep
        border.color: Theme.accent
        border.width: 1
        z: 5
        x: Math.max(0, Math.min(root.leftW + (root.hoverHour + 1) * (root.cellW + root.gap) - width, root.width - width))
        y: Math.max(0, root.topH + root.hoverDay * (root.cellH + root.gap) - 28)
        Text {
            id: tipText
            anchors.centerIn: parent
            text: {
                if (!tip.cell) return ""
                var wr = tip.cell.winRate >= 0 ? " · " + Math.round(tip.cell.winRate * 100) + "% WR" : ""
                var games = tip.cell.games === 1 ? qsTr("1 partida") : qsTr("%1 partidas").arg(tip.cell.games)
                return root.dayNames[root.hoverDay] + " " + root.hoverHour + ":00 — " + games + wr
            }
            color: Theme.highlight
            font.family: Theme.fBody
            font.pixelSize: 13
        }
    }
}
