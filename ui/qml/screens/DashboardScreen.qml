import QtQuick
import Deadlock 1.0
import "../theme"
import "../components"

// Pantalla 1: Resumen. Cartel del heroe principal con tus 2 cifras clave (winrate y racha),
// 4 KPI compactos en cuadricula, rango actual, ultimas 20 y mejores heroes.
Item {
    id: screen
    property int screenIndex: 0
    Component.onCompleted: Dashboard.enter()

    readonly property var d: Dashboard.data
    readonly property bool ready: Dashboard.state === "ready"
    readonly property var lead: (screen.d && screen.d.topHeroes && screen.d.topHeroes.length > 0) ? screen.d.topHeroes[0] : null
    onReadyChanged: if (ready) { heroIn.replay(); kpiIn.replay(); bottomIn.replay() }

    // dos cifras clave del cartel: winrate global y racha actual
    function keyStats() {
        var s = screen.d
        if (!s || s.matches === undefined) return []
        var known = s.winRate !== null && s.winRate !== undefined
        return [
            { label: qsTr("Winrate"), value: s.winRateText,
              color: !known ? Theme.textDim : (s.winRate >= 0.5 ? Theme.winLight : Theme.lossLight),
              sub: s.wins + " V · " + s.losses + " D" },
            { label: qsTr("Racha"),
              value: s.streakKind === "" ? "—" : (s.streakText + " " + (s.streakKind === "win" ? qsTr("V") : qsTr("D"))),
              color: s.streakKind === "loss" ? Theme.lossLight : (s.streakKind === "win" ? Theme.winLight : Theme.textDim),
              sub: s.streakKind === "" ? qsTr("sin partidas decididas") : s.streakLabel }
        ]
    }

    // 4 KPI compactos: KDA, souls/min, partidas y victorias
    function minorKpis() {
        var s = screen.d
        if (!s || s.matches === undefined) return []
        var nan = NaN
        return [
            { label: qsTr("KDA"), value: s.kdaText,
              number: (s.kda === null || s.kda === undefined) ? nan : s.kda, decimals: 2,
              sub: s.avgKillsText + " / " + s.avgDeathsText + " / " + s.avgAssistsText + "  K/D/A",
              icon: "burst", accent: Theme.gold },
            { label: qsTr("Souls / min"), value: s.soulsMinText,
              number: (s.soulsMin === null || s.soulsMin === undefined) ? nan : s.soulsMin, decimals: 0,
              sub: qsTr("net worth por minuto"), icon: "soul", accent: Theme.souls },
            { label: qsTr("Partidas"), value: String(s.matches), number: s.matches, decimals: 0,
              sub: qsTr("Última: ") + s.lastMatchText, icon: "history", accent: Theme.accent },
            { label: qsTr("Victorias"), value: String(s.wins), number: s.wins, decimals: 0,
              sub: s.losses + " " + qsTr("derrotas"), icon: "check", accent: Theme.winLight }
        ]
    }

    // ------------------------------------------------------------- cabecera
    DLPageHeader {
        id: header
        x: Theme.pagePad
        y: 16
        width: parent.width - Theme.pagePad * 2
        height: 92
        index: "01"
        kicker: "Deadlock Ledger"
        title: qsTr("Resumen")
        subtitle: qsTr("Tu rendimiento en Deadlock, de un vistazo")

        Row {
            visible: screen.ready
            spacing: 8
            DLIcon { name: "clock"; size: 13; tint: Theme.textMute; anchors.verticalCenter: parent.verticalCenter }
            Text {
                text: qsTr("Última partida: ") + (screen.d.lastMatchText || "—")
                color: Theme.textDim
                font.family: Theme.fBody
                font.pixelSize: 14
                anchors.verticalCenter: parent.verticalCenter
            }
        }
    }

    // ------------------------------------------------------------- estados
    Item {
        anchors.top: header.bottom
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        anchors.leftMargin: Theme.pagePad
        anchors.rightMargin: Theme.pagePad
        anchors.topMargin: 8
        anchors.bottomMargin: 18

        DLStateView {
            anchors.fill: parent
            visible: Dashboard.state !== "ready"
            state: Dashboard.state
            message: Dashboard.state === "offline" ? qsTr("No se pudo leer la base local ni sincronizar. Revisa tu conexión.")
                : Dashboard.state === "error" ? Dashboard.errorText
                : Dashboard.state === "empty" ? (App.syncing
                    ? qsTr("Descargando tus partidas de deadlock-api.com…")
                    : qsTr("Todavía no hay partidas guardadas para este jugador. Sincroniza desde Ajustes o con el botón de actualizar."))
                : ""
            onAction: Dashboard.retry()
        }

        // ------------------------------------------------------------- contenido
        Flickable {
            id: flick
            visible: screen.ready
            anchors.fill: parent
            clip: true
            contentWidth: width
            contentHeight: col.height + 4
            boundsBehavior: Flickable.StopAtBounds

            Column {
                id: col
                width: flick.width
                spacing: 14

                // ================= cartel del heroe principal + 2 cifras clave
                DLEntrance {
                    id: heroIn
                    width: parent.width
                    height: 236
                    order: 0
                    DLCard {
                    id: heroBand
                    width: parent.width
                    height: 236
                    pad: 0
                    active: true
                    clip: true
                    radius: 18

                    readonly property bool wide: width >= 1000
                    HoverHandler { id: bandHover }

                    // planos diagonales de fondo (eco de la ilustracion)
                    Rectangle {
                        visible: Theme.effects
                        x: parent.width - 430; y: -140
                        width: 230; height: 540
                        rotation: 24
                        color: Theme.alpha(Theme.accentDeep, 0.5)
                    }
                    Rectangle {
                        visible: Theme.effects
                        x: parent.width - 330; y: -140
                        width: 2; height: 540
                        rotation: 24
                        color: Theme.alpha(Theme.accent, 0.4)
                    }
                    Rectangle {
                        visible: Theme.effects
                        x: parent.width - 250; y: -140
                        width: 1; height: 540
                        rotation: 24
                        color: Theme.alpha(Theme.accent, 0.18)
                    }
                    DLAnimatedImage {
                        id: bannerArt
                        visible: heroBand.wide && screen.lead !== null && screen.lead.art !== ""
                        anchors.right: parent.right
                        anchors.rightMargin: 24
                        anchors.bottom: parent.bottom
                        anchors.bottomMargin: -22
                        height: parent.height + 30
                        width: height
                        source: screen.lead !== null ? screen.lead.art : ""
                        sourceSizeH: Math.round(height * 2)
                        sourceSizeW: Math.round(height * 2)
                        fillMode: Image.PreserveAspectFit
                        hAlign: Image.AlignRight
                        vAlign: Image.AlignBottom
                        hovered: bandHover.hovered
                        zoomOnHover: true
                        hoverScale: 1.035
                        floatMotion: true
                    }
                    // si el render no existe, placa con inicial del heroe
                    DLHeroPlate {
                        visible: heroBand.wide && screen.lead !== null && !bannerArt.ready
                        anchors.right: parent.right
                        anchors.rightMargin: 86
                        anchors.verticalCenter: parent.verticalCenter
                        size: 176
                        showTick: false
                        art: screen.lead !== null ? screen.lead.art : ""
                        heroName: screen.lead !== null ? screen.lead.name : "?"
                        accent: screen.lead !== null ? screen.lead.accent : Theme.accent
                    }
                    // velo para que la tipografia respire sobre el arte
                    Rectangle {
                        anchors.fill: parent
                        gradient: Gradient {
                            orientation: Gradient.Horizontal
                            GradientStop { position: 0.0; color: Theme.alpha(Theme.bg0, 0.80) }
                            GradientStop { position: 0.55; color: Theme.alpha(Theme.bg0, 0.30) }
                            GradientStop { position: 0.9; color: Theme.alpha(Theme.bg0, 0.0) }
                        }
                    }

                    // identidad del heroe
                    Item {
                        id: identity
                        x: 30
                        anchors.verticalCenter: parent.verticalCenter
                        width: keyStats.x - 16 - x
                        height: idCol.height

                        Column {
                            id: idCol
                            width: parent.width
                            spacing: 0

                            Row {
                                spacing: 9
                                Rectangle { width: 18; height: 2; color: Theme.gold; anchors.verticalCenter: parent.verticalCenter }
                                Text {
                                    text: qsTr("HÉROE PRINCIPAL").toUpperCase()
                                    color: Theme.gold
                                    font.family: Theme.fBody
                                    font.weight: Font.Bold
                                    font.pixelSize: Theme.fsKicker
                                    font.letterSpacing: 2.8
                                }
                            }
                            Item { width: 1; height: 4 }
                            Text {
                                width: parent.width
                                text: screen.lead !== null ? String(screen.lead.name).toUpperCase() : "—"
                                color: Theme.text
                                font.family: Theme.fDisplay
                                font.pixelSize: 44
                                font.letterSpacing: 1.2
                                elide: Text.ElideRight
                            }
                            Item {
                                width: parent.width
                                height: 14
                                DLOrnament {
                                    width: Math.min(parent.width, 280)
                                    height: 10
                                    tint: Theme.brass
                                }
                            }
                            Item { width: 1; height: 6 }
                            Row {
                                spacing: 12

                                // icono de heroe de la wiki (si falta, placa con inicial)
                                Item {
                                    width: 36; height: 36
                                    anchors.verticalCenter: parent.verticalCenter
                                    DLHeroPlate {
                                        anchors.fill: parent
                                        size: 36
                                        showTick: false
                                        art: screen.lead !== null ? (screen.lead.icon || screen.lead.art || "") : ""
                                        heroName: screen.lead !== null ? screen.lead.name : "?"
                                        accent: screen.lead !== null ? screen.lead.accent : Theme.accent
                                    }
                                }
                                Column {
                                    anchors.verticalCenter: parent.verticalCenter
                                    spacing: 0
                                    visible: screen.lead !== null
                                    Text {
                                        text: screen.lead !== null
                                            ? (screen.lead.games + " " + (screen.lead.games === 1 ? qsTr("partida") : qsTr("partidas")))
                                            : ""
                                        color: Theme.text
                                        font.family: Theme.fBody
                                        font.weight: Font.DemiBold
                                        font.pixelSize: 15
                                    }
                                    Text {
                                        text: screen.lead !== null
                                            ? (screen.lead.winRateText + " " + qsTr("winrate") + "  ·  " + screen.lead.kdaText + " KDA")
                                            : ""
                                        color: Theme.textDim
                                        font.family: Theme.fBody
                                        font.pixelSize: 13
                                    }
                                }
                                DLButton {
                                    anchors.verticalCenter: parent.verticalCenter
                                    text: qsTr("Ver historial")
                                    icon: "chevron-right"
                                    compact: true
                                    enabled: screen.lead !== null
                                    onClicked: App.openHeroHistory(screen.lead.heroId)
                                }
                            }
                        }
                    }

                    // dos cifras clave: winrate y racha
                    Item {
                        id: keyStats
                        width: heroBand.wide ? 330 : 262
                        height: 132
                        anchors.right: parent.right
                        anchors.rightMargin: heroBand.wide ? 24 + 236 + 12 : 22
                        anchors.verticalCenter: parent.verticalCenter

                        readonly property var stats: screen.keyStats()
                        readonly property real colW: (width - 28) / 2

                        Repeater {
                            model: keyStats.stats
                            Item {
                                x: index * (keyStats.colW + 28)
                                y: 0
                                width: keyStats.colW
                                height: keyStats.height

                                Text {
                                    x: 0; y: 0
                                    width: parent.width
                                    text: String(modelData.label).toUpperCase()
                                    color: Theme.textDim
                                    font.family: Theme.fBody
                                    font.weight: Font.DemiBold
                                    font.pixelSize: Theme.fsKicker
                                    font.letterSpacing: 2.2
                                    elide: Text.ElideRight
                                }
                                Rectangle {
                                    x: 0; y: 22
                                    width: 20; height: 2
                                    color: modelData.color
                                    opacity: 0.9
                                }
                                Text {
                                    x: -1; y: 26
                                    width: parent.width + 2
                                    text: modelData.value
                                    color: modelData.color
                                    font.family: Theme.fNum
                                    font.weight: Font.Bold
                                    font.pixelSize: 54
                                    fontSizeMode: Text.HorizontalFit
                                    minimumPixelSize: 30
                                    elide: Text.ElideRight
                                }
                                Text {
                                    x: 0; y: 88
                                    width: parent.width
                                    text: modelData.sub
                                    color: Theme.textDim
                                    font.family: Theme.fBody
                                    font.pixelSize: 13
                                    elide: Text.ElideRight
                                }
                            }
                        }
                        // filete vertical entre las dos cifras
                        Rectangle {
                            x: keyStats.colW + 14
                            y: 8
                            width: 1
                            height: parent.height - 20
                            color: Theme.alpha(Theme.text, 0.12)
                        }
                    }
                    }
                }

                // ================= rango actual + 4 KPI compactos
                DLEntrance {
                    id: kpiIn
                    width: parent.width
                    height: 116
                    order: 1
                Row {
                    width: parent.width
                    height: 116
                    spacing: 14

                    DLRankCard {
                        id: rankCard
                        width: Math.round((parent.width - 14) * 0.52)
                        height: 116
                    }

                    DLCard {
                        id: kpiCard
                        width: parent.width - rankCard.width - 14
                        height: 116
                        pad: 0
                        radius: 16

                        Item {
                            anchors.fill: parent
                            anchors.leftMargin: 16
                            anchors.rightMargin: 10
                            anchors.topMargin: 4
                            anchors.bottomMargin: 4

                            Grid {
                                id: kpiGrid
                                anchors.fill: parent
                                columns: 2
                                Repeater {
                                    model: screen.minorKpis()
                                    DLEntrance {
                                        width: kpiGrid.width / 2
                                        height: kpiGrid.height / 2
                                        order: index
                                        rise: false
                                        DLStat {
                                            anchors.fill: parent
                                            compact: true
                                            label: modelData.label
                                            value: modelData.value
                                            number: modelData.number
                                            decimals: modelData.decimals || 0
                                            suffix: modelData.suffix || ""
                                            sub: modelData.sub
                                            icon: modelData.icon
                                            accent: modelData.accent
                                            animate: Dashboard.animateKpi
                                        }
                                    }
                                }
                            }
                            // filetes separadores (vertical y horizontal)
                            Rectangle {
                                x: Math.round(parent.width / 2)
                                anchors.verticalCenter: parent.verticalCenter
                                width: 1; height: parent.height - 22
                                color: Theme.alpha(Theme.text, 0.09)
                            }
                            Rectangle {
                                y: Math.round(parent.height / 2)
                                anchors.horizontalCenter: parent.horizontalCenter
                                width: parent.width - 8; height: 1
                                color: Theme.alpha(Theme.text, 0.09)
                            }
                        }
                    }
                }
                }

                // ================= informe semanal, metas y coach
                DLEntrance {
                    id: insightIn
                    width: parent.width
                    height: 286
                    order: 2
                Row {
                    width: parent.width
                    height: 286
                    spacing: 14

                    DLPanel {
                        width: Math.round((parent.width - 14) * 0.58)
                        height: 286
                        title: qsTr("Informe de la semana")
                        subtitle: qsTr("últimos 7 días frente a los 7 anteriores")
                        icon: "trends"

                        Column {
                            width: parent.width
                            spacing: 8
                            Repeater {
                                model: (screen.d.report && screen.d.report.lines) || []
                                Text {
                                    width: parent.width
                                    wrapMode: Text.WordWrap
                                    text: modelData
                                    color: Theme.text
                                    font.family: Theme.fBody
                                    font.pixelSize: 14
                                }
                            }
                            Rectangle { width: parent.width; height: 1; color: Theme.alpha(Theme.brass, 0.35) }
                            Text {
                                text: qsTr("Meta semanal: ") + ((screen.d.goals && screen.d.goals.games) || 0) + "/"
                                    + ((screen.d.goals && screen.d.goals.gamesGoal) || 0) + qsTr(" partidas · ")
                                    + ((screen.d.goals && screen.d.goals.wins) || 0) + "/"
                                    + ((screen.d.goals && screen.d.goals.winsGoal) || 0) + qsTr(" victorias")
                                color: (screen.d.goals && screen.d.goals.done) ? Theme.winLight : Theme.textDim
                                font.family: Theme.fBody
                                font.weight: Font.DemiBold
                                font.pixelSize: 14
                            }
                            DLButton {
                                compact: true
                                icon: "download"
                                text: qsTr("Compartir tarjeta")
                                onClicked: Dashboard.shareCard()
                            }
                        }
                    }

                    DLPanel {
                        width: parent.width - Math.round((parent.width - 14) * 0.58) - 14
                        height: 286
                        title: qsTr("Coach")
                        subtitle: qsTr("patrones detectados en tus datos locales")
                        icon: "burst"

                        Column {
                            width: parent.width
                            spacing: 10
                            Repeater {
                                model: screen.d.insights || []
                                Column {
                                    width: parent.width
                                    spacing: 2
                                    Text {
                                        text: modelData.title
                                        color: modelData.tone === "good" ? Theme.winLight
                                            : (modelData.tone === "warn" ? Theme.lossLight : Theme.gold)
                                        font.family: Theme.fBody
                                        font.weight: Font.DemiBold
                                        font.pixelSize: 14
                                    }
                                    Text {
                                        width: parent.width
                                        wrapMode: Text.WordWrap
                                        text: modelData.text
                                        color: Theme.textDim
                                        font.family: Theme.fBody
                                        font.pixelSize: 13
                                    }
                                }
                            }
                            Text {
                                visible: (screen.d.insights || []).length === 0
                                width: parent.width
                                wrapMode: Text.WordWrap
                                text: qsTr("Juega algunas partidas más para ver patrones y recomendaciones.")
                                color: Theme.textDim
                                font.family: Theme.fBody
                                font.pixelSize: 14
                            }
                        }
                    }
                }
                }

                // ================= forma reciente, sesión y récords
                DLEntrance {
                    id: growthIn
                    width: parent.width
                    height: 244
                    order: 2
                    DLGrowthRow { anchors.fill: parent; d: screen.d }
                }

                DLEntrance {
                    id: bottomIn
                    width: parent.width
                    height: 356
                    order: 3
                Row {
                    width: parent.width
                    height: 356
                    spacing: 14

                    DLPanel {
                        width: Math.round((parent.width - 14) * 0.58)
                        height: 356
                        title: qsTr("Últimas 20 partidas")
                        subtitle: qsTr("clic en un resultado para ver el detalle")

                        Column {
                            width: parent.width
                            spacing: 8

                                                            Row {
                                    id: strip
                                    width: parent.width
                                    height: 34
                                    spacing: 5
                                    property string hoverName: ""
                                    Repeater {
                                        model: screen.d.last20 || []
                                        Item {
                                            width: (strip.width - 19 * 5) / 20
                                            height: 34
                                            readonly property bool hot: cellMouse.containsMouse
                                            scale: hot ? 1.12 : 1.0
                                            z: hot ? 2 : 0
                                            Behavior on scale {
                                                enabled: Theme.motion
                                                NumberAnimation { duration: Theme.durFast; easing.type: Easing.OutCubic }
                                            }
                                            Rectangle {
                                                anchors.fill: parent
                                                radius: 4
                                                color: modelData.known
                                                    ? Theme.alpha(modelData.won ? Theme.win : Theme.loss, hot ? 0.46 : 0.16)
                                                    : Theme.bg3
                                                Behavior on color {
                                                    enabled: Theme.motion
                                                    ColorAnimation { duration: Theme.durFast }
                                                }
                                            }
                                        Rectangle {
                                            width: parent.width; height: 2
                                            radius: 1
                                            color: modelData.known
                                                ? (modelData.won ? Theme.win : Theme.lossLight)
                                                : Theme.brassDim
                                            opacity: hot ? 1.0 : 0.75
                                        }
                                        Text {
                                            anchors.centerIn: parent
                                            anchors.verticalCenterOffset: 1
                                            text: modelData.result
                                            color: modelData.won ? Theme.winLight : Theme.lossLight
                                            font.family: Theme.fNum
                                            font.weight: Font.Bold
                                            font.pixelSize: 20
                                        }
                                        MouseArea {
                                            id: cellMouse
                                            anchors.fill: parent
                                            hoverEnabled: true
                                            cursorShape: Qt.PointingHandCursor
                                            onClicked: App.openMatch(modelData.matchId)
                                            onEntered: strip.hoverName = modelData.heroName + " · " + (modelData.won ? qsTr("Victoria") : qsTr("Derrota"))
                                            onExited: strip.hoverName = ""
                                        }
                                    }
                                }
                            }
                            Text {
                                width: parent.width
                                height: 18
                                text: strip.hoverName !== "" ? strip.hoverName : qsTr("Los 20 resultados más recientes, del más nuevo al más antiguo")
                                color: strip.hoverName !== "" ? Theme.highlight : Theme.textMute
                                font.family: Theme.fBody
                                font.pixelSize: 13
                                elide: Text.ElideRight
                            }
                            DLSparkline {
                                width: parent.width
                                height: 176
                                points: screen.d.sparkline || []
                                lineColor: Theme.accent
                                suffix: "%"
                                decimals: 1
                                fixedMin: 0
                                fixedMax: 100
                                labelStart: qsTr("Inicio")
                                labelEnd: qsTr("Ahora")
                            }
                        }
                    }

                    DLPanel {
                        width: parent.width
                        height: 150
                        title: qsTr("Nuevas metricas")
                        subtitle: qsTr("rachas, logros y recomendaciones")
                        icon: "bolt"

                        Column {
                            width: parent.width
                            spacing: 8
                            Text {
                                text: qsTr("Racha actual: ") + (screen.d.streakText || "—") + "  ·  " + qsTr("Mejor racha: ") + ((screen.d.bestStreak && screen.d.bestStreak.win) || 0)
                                color: Theme.text
                                font.family: Theme.fBody
                                font.pixelSize: 15
                            }
                            Text {
                                text: qsTr("Probabilidad de victoria: ") + ((screen.d.winProbability || 0.5) * 100).toFixed(0) + "%"
                                color: Theme.textDim
                                font.family: Theme.fBody
                                font.pixelSize: 15
                            }
                            Text {
                                text: qsTr("Logros: ") + ((screen.d.achievements || []).length)
                                color: Theme.textDim
                                font.family: Theme.fBody
                                font.pixelSize: 14
                            }
                            Text {
                                text: qsTr("Heroes recomendados: ") + ((screen.d.heroPicks || []).map(function(h){ return h.hero; }).join(", ") || "—")
                                color: Theme.textDim
                                font.family: Theme.fBody
                                font.pixelSize: 14
                                width: parent.width
                                wrapMode: Text.WordWrap
                            }
                        }
                    }

                    DLPanel {
                        width: parent.width - Math.round((parent.width - 14) * 0.58) - 14
                        height: 356
                        title: qsTr("Mejores héroes")
                        subtitle: qsTr("por partidas jugadas")

                        Column {
                            width: parent.width
                            spacing: 0
                            Repeater {
                                model: (screen.d.topHeroes || []).slice(0, 5)
                                DLEntrance {
                                    width: parent.width
                                    height: 46
                                    order: index + 3
                                    rise: false
                                    Item {
                                        anchors.fill: parent
                                        Rectangle {
                                            anchors.bottom: parent.bottom
                                            width: parent.width; height: 1
                                            color: Theme.alpha(Theme.text, 0.07)
                                        }
                                        Text {
                                            x: 0
                                            anchors.verticalCenter: parent.verticalCenter
                                            text: ("0" + (index + 1)).slice(-2)
                                            color: index === 0 ? Theme.gold : Theme.textMute
                                            font.family: Theme.fNum
                                            font.weight: Font.Bold
                                            font.pixelSize: 16
                                            font.letterSpacing: 0.8
                                        }
                                        DLHeroPlate {
                                            x: 28
                                            anchors.verticalCenter: parent.verticalCenter
                                            size: 36
                                            art: modelData.art
                                            heroName: modelData.name
                                            accent: modelData.accent
                                        }
                                        Column {
                                            anchors.left: parent.left
                                            anchors.leftMargin: 74
                                            anchors.right: wrText.left
                                            anchors.rightMargin: 10
                                            anchors.verticalCenter: parent.verticalCenter
                                            spacing: 0
                                            Text {
                                                width: parent.width
                                                text: modelData.name
                                                color: Theme.text
                                                font.family: Theme.fBody
                                                font.weight: Font.DemiBold
                                                font.pixelSize: 16
                                                elide: Text.ElideRight
                                            }
                                            Text {
                                                text: modelData.games + (modelData.games === 1 ? qsTr(" partida") : qsTr(" partidas"))
                                                color: Theme.textDim
                                                font.family: Theme.fBody
                                                font.pixelSize: 13
                                            }
                                        }
                                        Text {
                                            id: wrText
                                            anchors.right: kdaText.left
                                            anchors.rightMargin: 14
                                            anchors.verticalCenter: parent.verticalCenter
                                            width: 78
                                            horizontalAlignment: Text.AlignRight
                                            text: modelData.winRateText
                                            color: modelData.winRate >= 0.5 ? Theme.winLight : (modelData.winRate < 0 ? Theme.textDim : Theme.lossLight)
                                            font.family: Theme.fNum
                                            font.weight: Font.Bold
                                            font.pixelSize: 24
                                        }
                                        Text {
                                            id: kdaText
                                            anchors.right: parent.right
                                            anchors.rightMargin: 6
                                            anchors.verticalCenter: parent.verticalCenter
                                            width: 68
                                            horizontalAlignment: Text.AlignRight
                                            text: modelData.kdaText + " KDA"
                                            color: Theme.textDim
                                            font.family: Theme.fNum
                                            font.pixelSize: 16
                                        }
                                        MouseArea {
                                            anchors.fill: parent
                                            cursorShape: Qt.PointingHandCursor
                                            onClicked: App.openHeroHistory(modelData.heroId)
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
                }
            }
        }
    }
}
