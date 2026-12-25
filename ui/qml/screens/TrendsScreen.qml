import QtQuick
import Deadlock 1.0
import "../theme"
import "../components"

// Pantalla 5: Tendencias. Winrate y souls/min en el tiempo, KDA semanal y heatmap dia/hora.
Item {
    id: screen
    property int screenIndex: 4
    Component.onCompleted: Trends.enter()

    readonly property var d: Trends.data
    readonly property bool ready: Trends.state === "ready"
    readonly property int windowSize: (Trends.windowOptions[Trends.windowIndex] || { value: 20 }).value
    readonly property var rankData: (screen.d && screen.d.rank) || ({})
    readonly property var rankPoints: rankData.points || []
    readonly property int rankChange: rankData.change || 0
    onReadyChanged: if (ready) { trend1.replay(); trend2.replay(); trend3.replay() }

    function weeklyBars() {
        var wk = screen.d.weekly || []
        var out = []
        for (var i = 0; i < wk.length; i++) {
            var g = wk[i].games
            out.push({
                label: wk[i].label,
                value: wk[i].kda,
                hint: wk[i].label + " · KDA " + wk[i].kda.toFixed(2) + " · " + g + (g === 1 ? qsTr(" partida") : qsTr(" partidas"))
            })
        }
        return out
    }

    // ------------------------------------------------------------- cabecera
    DLPageHeader {
        id: header
        x: Theme.pagePad
        y: 18
        width: parent.width - Theme.pagePad * 2
        index: "05"
        kicker: "Deadlock Ledger"
        title: qsTr("Tendencias")
        subtitle: qsTr("Evolución de tu rendimiento y tus horarios de juego")

        Text {
            anchors.verticalCenter: parent.verticalCenter
            text: qsTr("Media móvil")
            color: Theme.textDim
            font.family: Theme.fBody
            font.pixelSize: 13
        }
        DLSelect {
            width: 148
            options: Trends.windowOptions
            currentIndex: Trends.windowIndex
            onActivated: (index) => Trends.setWindowIndex(index)
        }
    }

    // ------------------------------------------------------------- estados
    DLStateView {
        anchors.top: header.bottom
        anchors.topMargin: 16
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        anchors.leftMargin: Theme.pagePad
        anchors.rightMargin: Theme.pagePad
        anchors.bottomMargin: 16
        visible: Trends.state !== "ready"
        state: Trends.state
        message: Trends.state === "empty" ? qsTr("No hay partidas guardadas para calcular tendencias.")
            : Trends.state === "offline" ? qsTr("No se pudo consultar la base local. Revisa tu conexión.") : Trends.errorText
        onAction: Trends.retry()
    }

    // ------------------------------------------------------------- contenido
    Flickable {
        visible: screen.ready
        anchors.top: header.bottom
        anchors.topMargin: 8
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        anchors.leftMargin: Theme.pagePad
        anchors.rightMargin: Theme.pagePad
        anchors.bottomMargin: 10
        clip: true
        contentWidth: width
        contentHeight: col.height + 8
        boundsBehavior: Flickable.StopAtBounds
        opacity: screen.ready ? 1 : 0
        Behavior on opacity {
            enabled: Theme.motion
            NumberAnimation { duration: Theme.durBase; easing.type: Easing.OutCubic }
        }

        Column {
            id: col
            width: parent.width
            spacing: 14

            DLEntrance {
                id: trend1
                width: parent.width
                height: 252
                order: 0
            Row {
                width: parent.width
                height: 252
                spacing: 14

                DLPanel {
                    width: Math.round((parent.width - 14) * 0.56)
                    height: 252
                    title: qsTr("Win rate en el tiempo")
                    subtitle: qsTr("media global ") + (screen.d.winRateText || "—")
                    icon: "trends"

                    DLSparkline {
                        anchors.fill: parent
                        points: screen.d.winRate || []
                        lineColor: Theme.accent
                        suffix: "%"
                        decimals: 1
                        fixedMin: 0
                        fixedMax: 100
                        labelStart: qsTr("Inicio")
                        labelEnd: qsTr("Ahora")
                    }
                    Text {
                        visible: (screen.d.winRate || []).length < 2
                        anchors.centerIn: parent
                        text: qsTr("Hacen falta más partidas decididas para dibujar la tendencia.")
                        color: Theme.textDim
                        font.family: Theme.fBody
                        font.pixelSize: Theme.fsBody
                    }
                }

                DLPanel {
                    width: parent.width - Math.round((parent.width - 14) * 0.56) - 14
                    height: 252
                    title: qsTr("Souls por minuto")
                    subtitle: qsTr("media global ") + (screen.d.soulsMinText || "—")
                    icon: "soul"

                    DLSparkline {
                        anchors.fill: parent
                        points: screen.d.souls || []
                        lineColor: Theme.souls
                        decimals: 0
                        fixedMin: 0
                        labelStart: qsTr("Inicio")
                        labelEnd: qsTr("Ahora")
                    }
                    Text {
                        visible: (screen.d.souls || []).length < 2
                        anchors.centerIn: parent
                        text: qsTr("Hacen falta más partidas para dibujar la tendencia.")
                        color: Theme.textDim
                        font.family: Theme.fBody
                        font.pixelSize: Theme.fsBody
                    }
                }
            }
            }

            DLEntrance {
                id: trend2
                width: parent.width
                height: 252
                order: 1
            Row {
                width: parent.width
                height: 252
                spacing: 14

                DLPanel {
                    width: Math.round((parent.width - 14) * 0.56)
                    height: 252
                    title: qsTr("KDA semanal")
                    subtitle: qsTr("media global ") + (screen.d.kdaText || "—")
                    icon: "burst"

                    DLBarChart {
                        anchors.fill: parent
                        bars: screen.weeklyBars()
                        barColor: Theme.gold
                    }
                    Text {
                        visible: (screen.d.weekly || []).length === 0
                        anchors.centerIn: parent
                        text: qsTr("Sin partidas suficientes.")
                        color: Theme.textDim
                        font.family: Theme.fBody
                        font.pixelSize: Theme.fsBody
                    }
                }

                DLPanel {
                    width: parent.width - Math.round((parent.width - 14) * 0.56) - 14
                    height: 252
                    title: qsTr("Partidas por día y hora")
                    subtitle: qsTr("hora local · más brillo = más partidas")
                    icon: "clock"

                    DLHeatmap {
                        y: 14
                        width: parent.width
                        cells: screen.d.heatmap || []
                        tint: Theme.accent
                    }
                }
            }

            }

            // ---------------- progreso de rango
            DLEntrance {
                id: trend3
                width: parent.width
                height: 196
                order: 2
            Row {
                width: parent.width
                height: 196
                spacing: 14

                DLPanel {
                    width: parent.width
                    height: 196
                    title: qsTr("Progreso de rango")
                    subtitle: screen.rankData.games > 0
                        ? (screen.rankPoints.length + " " + qsTr("puntos") + "  ·  "
                           + (screen.rankChange > 0 ? "+" : "") + screen.rankChange + " " + qsTr("niveles") + "  ·  "
                           + (App.rank.name || qsTr("rango actual")))
                        : qsTr("Sin partidas clasificatorias con rango todavía")
                    icon: "shield"

                    DLSparkline {
                        anchors.fill: parent
                        points: screen.rankPoints
                        lineColor: Theme.gold
                        decimals: 0
                        fixedMin: 0
                        labelStart: qsTr("Inicio")
                        labelEnd: qsTr("Ahora")
                    }
                    Text {
                        visible: screen.rankPoints.length < 2
                        anchors.centerIn: parent
                        text: qsTr("Juega partidas clasificatorias y sincroniza para dibujar tu progreso.")
                        color: Theme.textDim
                        font.family: Theme.fBody
                        font.pixelSize: Theme.fsBody
                    }
                }
            }
            }

            // ---------------- objetos mas ganadores
            DLEntrance {
                id: trend4
                width: parent.width
                height: 320
                order: 3
            Row {
                width: parent.width
                height: 320
                spacing: 14

                DLPanel {
                    width: parent.width
                    height: 320
                    title: qsTr("Objetos más ganadores")
                    subtitle: qsTr("winrate por objeto en las partidas con build guardado")
                    icon: "diamond"

                    Column {
                        width: parent.width
                        spacing: 4
                        Repeater {
                            model: screen.d.items || []
                            Row {
                                width: parent.width
                                height: 24
                                spacing: 10
                                Item {
                                    width: 24; height: 24
                                    anchors.verticalCenter: parent.verticalCenter
                                    Rectangle {
                                        anchors.fill: parent
                                        radius: 5
                                        color: Theme.panelDeep
                                        border.width: 1
                                        border.color: Theme.alpha(Theme.text, 0.10)
                                    }
                                    Image {
                                        id: trendItemIcon
                                        anchors.fill: parent
                                        anchors.margins: 3
                                        source: modelData.icon || ""
                                        sourceSize.width: 48
                                        sourceSize.height: 48
                                        fillMode: Image.PreserveAspectFit
                                        asynchronous: true
                                        cache: true
                                        smooth: true
                                        visible: status === Image.Ready
                                    }
                                    DLIcon {
                                        visible: trendItemIcon.status !== Image.Ready
                                        anchors.centerIn: parent
                                        name: "diamond"
                                        size: 12
                                        tint: Theme.accent
                                    }
                                }
                                Text {
                                    width: parent.width - 208
                                    anchors.verticalCenter: parent.verticalCenter
                                    text: modelData.name
                                    color: Theme.text
                                    font.family: Theme.fBody
                                    font.pixelSize: 14
                                    elide: Text.ElideRight
                                }
                                Text {
                                    width: 70
                                    anchors.verticalCenter: parent.verticalCenter
                                    horizontalAlignment: Text.AlignRight
                                    text: modelData.games + qsTr(" partidas")
                                    color: Theme.textDim
                                    font.family: Theme.fBody
                                    font.pixelSize: 13
                                }
                                Text {
                                    width: 76
                                    anchors.verticalCenter: parent.verticalCenter
                                    horizontalAlignment: Text.AlignRight
                                    text: modelData.winRateText
                                    color: modelData.winRate >= 0.5 ? Theme.winLight : Theme.lossLight
                                    font.family: Theme.fNum
                                    font.weight: Font.Bold
                                    font.pixelSize: 17
                                }
                            }
                        }
                        Text {
                            visible: (screen.d.items || []).length === 0
                            width: parent.width
                            wrapMode: Text.WordWrap
                            text: qsTr("Sin objetos registrados todavía. Abre el detalle de tus partidas para guardarlos.")
                            color: Theme.textDim
                            font.family: Theme.fBody
                            font.pixelSize: 14
                        }
                    }
                }
            }
            }

            // ---------------- modos, horarios y etiquetas
            DLEntrance {
                id: trend5
                width: parent.width
                height: 238
                order: 4
                DLTrendsExtraRow { anchors.fill: parent; d: screen.d }
            }

        }
    }
}
