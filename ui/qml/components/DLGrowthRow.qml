import QtQuick
import "../theme"

// Fila del Resumen: forma reciente, sesión/tilt y récords personales.
Row {
    id: root
    property var d: ({})
    property var form: (d && d.form) || ({})
    property var session: (d && d.session) || ({})
    property var tilt: (session && session.tilt) || ({})
    property var records: (d && d.records) || []
    property var pips: ((session && session.lastResults) || []).slice(-10)
    property color trendColor: form && form.trend === "up" ? Theme.winLight
        : (form && form.trend === "down" ? Theme.lossLight : Theme.gold)
    property string trendIcon: form && form.trend === "up" ? "arrow-up"
        : (form && form.trend === "down" ? "arrow-down" : "trends")
    spacing: 14
    height: 244

    // ---------------------------------------------------------- forma reciente
    DLPanel {
        width: Math.round((root.width - 14) * 0.34)
        height: 244
        title: qsTr("Forma reciente")
        subtitle: qsTr("últimas 20 frente a las 20 anteriores")
        icon: "trends"

        Item {
            width: parent.width
            height: parent.height

            Row {
                id: formHead
                width: parent.width
                height: 48
                spacing: 10

                Rectangle {
                    width: 44; height: 44
                    radius: Theme.radius
                    color: Theme.alpha(root.trendColor, 0.14)
                    border.width: 1
                    border.color: Theme.alpha(root.trendColor, 0.55)
                    DLIcon {
                        anchors.centerIn: parent
                        name: root.trendIcon
                        size: 22
                        tint: root.trendColor
                    }
                }
                Column {
                    width: parent.width - 54
                    anchors.verticalCenter: parent.verticalCenter
                    spacing: 0
                    Text {
                        text: (root.form && root.form.deltaText) || "—"
                        color: root.trendColor
                        font.family: Theme.fNum
                        font.weight: Font.Bold
                        font.pixelSize: 25
                    }
                    Text {
                        width: parent.width
                        elide: Text.ElideRight
                        text: qsTr("Winrate: ") + ((root.form && root.form.winRateText) || "—")
                            + qsTr(" vs ") + ((root.form && root.form.prevWinRateText) || "—")
                        color: Theme.textDim
                        font.family: Theme.fBody
                        font.pixelSize: 13
                    }
                }
            }

            Item {
                id: formBars
                anchors.top: formHead.bottom
                anchors.topMargin: 8
                width: parent.width
                height: 38

                function pct(value) {
                    return Math.max(0, Math.min(100, Number(value || 0)))
                }
                Item {
                    width: parent.width; height: 16
                    Text {
                        width: 62
                        anchors.verticalCenter: parent.verticalCenter
                        text: qsTr("Reciente")
                        color: Theme.text
                        font.family: Theme.fBody
                        font.pixelSize: 13
                        elide: Text.ElideRight
                    }
                    Rectangle {
                        x: 68; y: 5
                        width: parent.width - 68 - 46
                        height: 6
                        radius: 3
                        color: Theme.alpha(Theme.bg0, 0.8)
                        Rectangle {
                            width: parent.width * formBars.pct(root.form.winRatePct) / 100
                            height: parent.height
                            radius: 3
                            color: root.form && root.form.winRatePct >= 50 ? Theme.win : Theme.loss
                        }
                    }
                    Text {
                        anchors.right: parent.right
                        anchors.verticalCenter: parent.verticalCenter
                        width: 40
                        horizontalAlignment: Text.AlignRight
                        text: (root.form && root.form.winRateText) || "—"
                        color: Theme.text
                        font.family: Theme.fNum
                        font.weight: Font.Bold
                        font.pixelSize: 14
                    }
                }
                Item {
                    y: 20
                    width: parent.width; height: 16
                    Text {
                        width: 62
                        anchors.verticalCenter: parent.verticalCenter
                        text: qsTr("Anterior")
                        color: Theme.textDim
                        font.family: Theme.fBody
                        font.pixelSize: 13
                        elide: Text.ElideRight
                    }
                    Rectangle {
                        x: 68; y: 5
                        width: parent.width - 68 - 46
                        height: 6
                        radius: 3
                        color: Theme.alpha(Theme.bg0, 0.8)
                        Rectangle {
                            width: parent.width * formBars.pct(root.form.prevWinRatePct) / 100
                            height: parent.height
                            radius: 3
                            color: Theme.alpha(Theme.textDim, 0.75)
                        }
                    }
                    Text {
                        anchors.right: parent.right
                        anchors.verticalCenter: parent.verticalCenter
                        width: 40
                        horizontalAlignment: Text.AlignRight
                        text: (root.form && root.form.prevWinRateText) || "—"
                        color: Theme.textDim
                        font.family: Theme.fNum
                        font.pixelSize: 14
                    }
                }
            }

            Text {
                anchors.top: formBars.bottom
                anchors.topMargin: 6
                width: parent.width
                maximumLineCount: 2
                wrapMode: Text.WordWrap
                elide: Text.ElideRight
                text: (root.form && root.form.verdict) || ""
                color: root.trendColor
                font.family: Theme.fBody
                font.pixelSize: 13
            }
        }
    }

    // ---------------------------------------------------------- sesión y tilt
    DLPanel {
        width: Math.round((root.width - 14) * 0.32)
        height: 244
        title: qsTr("Sesión y tilt")
        subtitle: qsTr("rachas de partidas y ánimo")
        icon: "gauge"

        Row {
            width: parent.width
            height: parent.height
            spacing: 12

            DLScoreRing {
                width: 86; height: 86
                anchors.verticalCenter: parent.verticalCenter
                value: (root.session && root.session.lastWinRate >= 0) ? root.session.lastWinRate : 0
                color: (root.session && root.session.lastWinRate >= 0.5) ? Theme.winLight
                    : ((root.session && root.session.lastWinRate >= 0) ? Theme.lossLight : Theme.textDim)
                label: ((root.session && root.session.lastWins) || 0) + "-"
                    + Math.max(0, ((root.session && root.session.lastGames) || 0) - ((root.session && root.session.lastWins) || 0))
                sub: (root.session && root.session.lastWinRateText) || "—"
                labelSize: 25
                subSize: 12
            }

            Column {
                width: parent.width - 98
                anchors.verticalCenter: parent.verticalCenter
                spacing: 5

                Text {
                    width: parent.width
                    elide: Text.ElideRight
                    text: qsTr("Última sesión: ") + ((root.session && root.session.lastGames) || 0)
                        + qsTr(" partidas · ") + ((root.session && root.session.bestSessionWins) || 0)
                        + qsTr(" mejor racha")
                    color: Theme.text
                    font.family: Theme.fBody
                    font.pixelSize: 14
                }
                Row {
                    spacing: 4
                    Repeater {
                        model: root.pips
                        Rectangle {
                            width: 14; height: 8
                            radius: 2
                            color: modelData === 1 ? Theme.win : (modelData === 0 ? Theme.loss : Theme.bg3)
                        }
                    }
                    Text {
                        visible: root.pips.length === 0
                        text: qsTr("Sin partidas en la última sesión")
                        color: Theme.textDim
                        font.family: Theme.fBody
                        font.pixelSize: 12
                    }
                }
                Row {
                    width: parent.width
                    spacing: 6
                    DLIcon {
                        name: (root.tilt && root.tilt.hasWarning) ? "alert" : "gauge"
                        size: 15
                        tint: (root.tilt && root.tilt.hasWarning) ? Theme.lossLight : Theme.accent
                        anchors.top: parent.top
                        anchors.topMargin: 2
                    }
                    Text {
                        width: parent.width - 21
                        maximumLineCount: 3
                        wrapMode: Text.WordWrap
                        elide: Text.ElideRight
                        text: (root.tilt && root.tilt.text) || ""
                        color: (root.tilt && root.tilt.hasWarning) ? Theme.lossLight : Theme.textDim
                        font.family: Theme.fBody
                        font.pixelSize: 13
                    }
                }
                Text {
                    width: parent.width
                    elide: Text.ElideRight
                    text: qsTr("Mejor sesión: ") + ((root.session && root.session.bestSessionWins) || 0)
                        + qsTr(" victorias en ") + ((root.session && root.session.bestSessionGames) || 0)
                        + qsTr(" partidas · ") + ((root.session && root.session.sessions) || 0) + qsTr(" sesiones")
                    color: Theme.textMute
                    font.family: Theme.fBody
                    font.pixelSize: 13
                }
            }
        }
    }

    // ---------------------------------------------------------- récords personales
    DLPanel {
        width: root.width - Math.round((root.width - 14) * 0.34) - Math.round((root.width - 14) * 0.32) - 28
        height: 244
        title: qsTr("Récords personales")
        subtitle: qsTr("tus mejores marcas en partidas guardadas")
        icon: "trophy"

        Grid {
            id: recordsGrid
            width: parent.width
            columns: 2
            columnSpacing: 14
            rowSpacing: 3
            Repeater {
                model: root.records.slice(0, 8)
                Item {
                    id: recItem
                    width: (recordsGrid.width - 14) / 2
                    height: 34
                    readonly property color tint: (modelData.accent && String(modelData.accent) !== "") ? modelData.accent : Theme.gold

                    Rectangle {
                        x: 0; y: 4
                        width: 24; height: 24
                        radius: 6
                        color: Theme.alpha(recItem.tint, 0.14)
                        border.width: 1
                        border.color: Theme.alpha(recItem.tint, 0.45)
                        DLIcon {
                            anchors.centerIn: parent
                            name: modelData.icon || "trophy"
                            size: 14
                            tint: recItem.tint
                        }
                    }
                    Column {
                        x: 32
                        width: parent.width - 32 - 72
                        anchors.verticalCenter: parent.verticalCenter
                        spacing: -2
                        Text {
                            width: parent.width
                            elide: Text.ElideRight
                            text: modelData.label
                            color: Theme.textDim
                            font.family: Theme.fBody
                            font.pixelSize: 13
                        }
                        Text {
                            width: parent.width
                            elide: Text.ElideRight
                            text: modelData.heroName || qsTr("General")
                            color: Theme.textMute
                            font.family: Theme.fBody
                            font.pixelSize: 12
                        }
                    }
                    Text {
                        anchors.right: parent.right
                        anchors.verticalCenter: parent.verticalCenter
                        width: 68
                        horizontalAlignment: Text.AlignRight
                        text: modelData.value
                        color: Theme.highlight
                        font.family: Theme.fNum
                        font.weight: Font.Bold
                        font.pixelSize: 19
                        elide: Text.ElideRight
                    }
                }
            }
        }
    }
}
