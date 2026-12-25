import QtQuick
import Deadlock 1.0
import "../theme"
import "../components"

// Pantalla de detalle de partida (se abre dentro de Historial). Timeline de souls,
// dano, build con iconos y Hidden King vs Archmother (silueta + degradado por equipo,
// plantilla clicable que abre el perfil en Resumen).
Item {
    id: screen
    property int screenIndex: 1
    Component.onCompleted: Detail.enter()

    Connections {
        target: App
        function onSelectedMatchIdChanged() {
            if (App.selectedMatchId > 0) Detail.loadFor(App.selectedMatchId)
        }
    }

    readonly property var d: Detail.data
    readonly property bool ready: Detail.state === "ready"
    onReadyChanged: if (ready) {
        bannerIn.replay(); timelineIn.replay(); damageIn.replay(); buildIn.replay(); teamsIn.replay()
        if (screen.compareMode) compareIn.replay()
        Audio.play(screen.d.won === true ? "victory" : "defeat")
    }
    readonly property var buildSlots: {
        var slots = (screen.d.build && screen.d.build.slots) || []
        var out = []
        for (var i = 0; i < slots.length; i++) {
            if (slots[i].items && slots[i].items.length > 0) out.push(slots[i])
        }
        return out
    }
    readonly property int buildMaxItems: {
        var m = 0
        for (var i = 0; i < screen.buildSlots.length; i++) m = Math.max(m, screen.buildSlots[i].items.length)
        return m
    }
    readonly property real buildPanelHeight: 74 + 20 + Math.max(64, screen.buildMaxItems * 36 - 4)
    readonly property var teams: screen.d.teams || []
    property bool compareMode: false
    property var comparePlayer: null

    function myPlayer() {
        for (var t = 0; t < screen.teams.length; t++) {
            var ps = screen.teams[t].players || []
            for (var i = 0; i < ps.length; i++) {
                if (ps[i].isPlayer) return ps[i]
            }
        }
        return null
    }
    function openMember(p) {
        if (screen.compareMode) {
            screen.comparePlayer = p
            return
        }
        if (p.accountId > 0 && p.accountId !== App.player) App.openPlayer(p.accountId)
    }
    function exportImage() {
        if (!screen.ready) return
        bannerCard.grabToImage(function(result) {
            Detail.saveImage(String(result.url))
        })
    }

    function timelinePoints() {
        var tl = screen.d.timeline || []
        var out = []
        for (var i = 0; i < tl.length; i++) out.push({ x: tl[i].t, y: tl[i].souls })
        return out
    }
    function slotColor(key) {
        if (key === "weapon") return Theme.weapon
        if (key === "vitality") return Theme.vitality
        if (key === "spirit") return Theme.spirit
        return Theme.accent
    }
    function slotTitle(key) {
        if (key === "weapon") return qsTr("Armas")
        if (key === "vitality") return qsTr("Vitalidad")
        if (key === "spirit") return qsTr("Espíritu")
        return qsTr("Otros")
    }
    function slotIcon(key) {
        if (key === "weapon" || key === "vitality" || key === "spirit") return key
        return "diamond"
    }
    // pose de la wiki: Gloat si gano, Critical (poca vida) si perdio; si falta, el render
    function poseSource() {
        var d = screen.d
        if (!d) return ""
        if (d.won) return d.gloat || d.art || ""
        return d.critical || d.art || ""
    }
    function compactClock(seconds) {
        var s = Math.max(0, Math.round(seconds || 0))
        return Math.floor(s / 60) + ":" + ("0" + (s % 60)).slice(-2)
    }

    // ------------------------------------------------------------- cabecera
    Item {
        id: header
        x: Theme.pagePad
        y: 14
        width: parent.width - Theme.pagePad * 2
        height: 86

        DLButton {
            id: backBtn
            anchors.left: parent.left
            anchors.bottom: parent.bottom
            anchors.bottomMargin: 8
            compact: true
            icon: "chevron-left"
            text: qsTr("Historial")
            onClicked: App.closeMatch()
        }
        DLPageHeader {
            anchors.left: backBtn.right
            anchors.leftMargin: 20
            anchors.right: parent.right
            height: 86
            index: "02"
            kicker: "Deadlock Ledger"
            title: qsTr("Detalle de partida")
            subtitle: screen.ready ? (screen.d.modeLabel + "  ·  " + screen.d.dateText) : ""

            DLButton {
                compact: true
                icon: "users"
                text: screen.compareMode ? qsTr("Cerrar comparación") : qsTr("Comparar")
                enabled: screen.ready && screen.d.hasTeams === true
                onClicked: {
                    screen.compareMode = !screen.compareMode
                    if (!screen.compareMode) screen.comparePlayer = null
                }
            }
            DLButton {
                compact: true
                icon: "download"
                text: qsTr("Exportar PNG")
                enabled: screen.ready
                onClicked: screen.exportImage()
            }
            DLButton {
                compact: true
                text: qsTr("Copiar resumen")
                enabled: screen.ready
                onClicked: Detail.copySummary()
            }
        }
    }

    // ------------------------------------------------------------- estados
    DLStateView {
        anchors.top: header.bottom
        anchors.topMargin: 10
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        anchors.leftMargin: Theme.pagePad
        anchors.rightMargin: Theme.pagePad
        anchors.bottomMargin: 16
        visible: Detail.state !== "ready"
        state: Detail.state
        message: Detail.state === "offline"
            ? qsTr("No se pudo descargar el detalle (sin conexión). El historial local sigue disponible.")
            : Detail.state === "error" ? Detail.errorText
            : Detail.state === "empty" ? qsTr("Elige una partida en el Resumen o en el Historial.") : ""
        showButton: Detail.state === "error" || Detail.state === "offline"
        onAction: Detail.retry()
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
        anchors.bottomMargin: 14
        clip: true
        contentWidth: width
        contentHeight: col.height + 8
        boundsBehavior: Flickable.StopAtBounds

        Column {
            id: col
            width: parent.width
            spacing: 14

            // ---------------- cartel de la partida
            DLEntrance {
                id: bannerIn
                width: parent.width
                height: 204
                order: 0
            DLCard {
                id: bannerCard
                width: parent.width
                height: 204
                pad: 0
                cut: 26
                active: true
                clip: true
                HoverHandler { id: bannerHover }

                DLResultFx {
                    anchors.fill: parent
                    won: screen.d.won === true
                    active: screen.ready && screen.d.won !== undefined
                }

                Rectangle {
                    visible: Theme.effects
                    x: parent.width - 330; y: -120
                    width: 170; height: 480
                    rotation: 24
                    color: Theme.alpha(Theme.accentDeep, 0.55)
                }
                Rectangle {
                    visible: Theme.effects
                    x: parent.width - 250; y: -120
                    width: 2; height: 480
                    rotation: 24
                    color: Theme.alpha(Theme.accent, 0.4)
                }
                DLAnimatedImage {
                    id: detailArt
                    visible: (screen.d.art || "") !== "" || screen.poseSource() !== ""
                    anchors.right: parent.right
                    anchors.rightMargin: 22
                    anchors.bottom: parent.bottom
                    anchors.bottomMargin: -18
                    height: parent.height + 26
                    width: height
                    source: screen.poseSource()
                    sourceSizeH: Math.round(height * 2)
                    sourceSizeW: Math.round(height * 2)
                    fillMode: Image.PreserveAspectFit
                    hAlign: Image.AlignRight
                    vAlign: Image.AlignBottom
                    hovered: bannerHover.hovered
                    zoomOnHover: true
                    hoverScale: 1.04
                    floatMotion: true
                }
                // si la pose no carga, placa con el retrato del heroe
                DLHeroPlate {
                    visible: !detailArt.ready && (screen.d.art || "") !== ""
                    anchors.right: parent.right
                    anchors.rightMargin: 120
                    anchors.verticalCenter: parent.verticalCenter
                    size: 150
                    showTick: false
                    art: screen.d.art || ""
                    heroName: screen.d.heroName || "?"
                    accent: screen.d.accent || Theme.accent
                }
                Rectangle {
                    anchors.fill: parent
                    gradient: Gradient {
                        orientation: Gradient.Horizontal
                        GradientStop { position: 0.0; color: Theme.alpha(Theme.bg0, 0.82) }
                        GradientStop { position: 0.58; color: Theme.alpha(Theme.bg0, 0.32) }
                        GradientStop { position: 0.86; color: Theme.alpha(Theme.bg0, 0.0) }
                    }
                }

                // bloque izquierdo: resultado + heroe + KDA
                Column {
                    x: 30
                    width: parent.width * 0.40
                    anchors.verticalCenter: parent.verticalCenter
                    spacing: 2

                    Row {
                        spacing: 12
                        DLScoreRing {
                            visible: screen.d.ratingGrade !== undefined
                            size: 58
                            value: (screen.d.ratingScore || 0) / 100
                            color: screen.d.ratingScore >= 70 ? Theme.winLight
                                : (screen.d.ratingScore >= 55 ? Theme.gold : Theme.lossLight)
                            label: screen.d.ratingGrade || "—"
                            sub: String(screen.d.ratingScore || 0)
                            labelSize: 21
                            subSize: 10
                            tickCount: 26
                        }
                        Column {
                            anchors.verticalCenter: parent.verticalCenter
                            spacing: 3
                            Row {
                                spacing: 8
                                DLBadge {
                                    label: screen.d.won ? qsTr("V") : qsTr("D")
                                    tint: screen.d.won ? Theme.win : Theme.lossLight
                                    fontSize: 15
                                }
                                Text {
                                    anchors.verticalCenter: parent.verticalCenter
                                    text: String(screen.d.resultText || "").toUpperCase()
                                    color: screen.d.won ? Theme.winLight : Theme.lossLight
                                    font.family: Theme.fBody
                                    font.weight: Font.Bold
                                    font.pixelSize: 13
                                    font.letterSpacing: 2.0
                                }
                            }
                            Text {
                                text: screen.d.ratingLabel || ""
                                color: Theme.textDim
                                font.family: Theme.fBody
                                font.pixelSize: 13
                            }
                        }
                    }
                    Text {
                        width: parent.width
                        text: String(screen.d.heroName || "").toUpperCase()
                        color: Theme.text
                        font.family: Theme.fDisplay
                        font.pixelSize: 48
                        font.letterSpacing: 1.2
                        elide: Text.ElideRight
                    }
                    Item { width: 1; height: 6 }
                    Row {
                        spacing: 28
                        Repeater {
                            model: [
                                { k: qsTr("Bajas"), v: screen.d.kills },
                                { k: qsTr("Muertes"), v: screen.d.deaths },
                                { k: qsTr("Asistencias"), v: screen.d.assists },
                                { k: qsTr("KDA"), v: screen.d.kdaText }
                            ]
                            Column {
                                spacing: 0
                                Text {
                                    text: String(modelData.k).toUpperCase()
                                    color: Theme.textDim
                                    font.family: Theme.fBody
                                    font.weight: Font.DemiBold
                                    font.pixelSize: 13
                                    font.letterSpacing: 1.6
                                }
                                Text {
                                    text: String(modelData.v === undefined ? "—" : modelData.v)
                                    color: Theme.text
                                    font.family: Theme.fNum
                                    font.weight: Font.Bold
                                    font.pixelSize: 28
                                }
                            }
                        }
                    }
                }

                // metricas derecha (a la izquierda del retrato)
                Row {
                    anchors.right: parent.right
                    anchors.rightMargin: 252
                    anchors.verticalCenter: parent.verticalCenter
                    spacing: 24
                    Column {
                        spacing: 0
                        Text {
                            text: qsTr("SOULS")
                            color: Theme.textDim
                            font.family: Theme.fBody
                            font.weight: Font.DemiBold
                            font.pixelSize: 13
                            font.letterSpacing: 1.6
                        }
                        Text {
                            text: screen.d.netWorthText || "—"
                            color: Theme.souls
                            font.family: Theme.fNum
                            font.weight: Font.Bold
                            font.pixelSize: 32
                        }
                    }
                    Column {
                        spacing: 0
                        Text {
                            text: qsTr("SOULS / MIN")
                            color: Theme.textDim
                            font.family: Theme.fBody
                            font.weight: Font.DemiBold
                            font.pixelSize: 13
                            font.letterSpacing: 1.6
                        }
                        Text {
                            text: screen.d.soulsMinText || "—"
                            color: Theme.text
                            font.family: Theme.fNum
                            font.weight: Font.Bold
                            font.pixelSize: 24
                        }
                    }
                    Column {
                        spacing: 0
                        Text {
                            text: qsTr("DURACIÓN")
                            color: Theme.textDim
                            font.family: Theme.fBody
                            font.weight: Font.DemiBold
                            font.pixelSize: 13
                            font.letterSpacing: 1.6
                        }
                        Text {
                            text: screen.d.durationText || "—"
                            color: Theme.text
                            font.family: Theme.fNum
                            font.weight: Font.Bold
                            font.pixelSize: 24
                        }
                    }
                }
            }
            }

            // ---------------- timeline de souls
            DLEntrance {
                id: timelineIn
                width: parent.width
                height: 258
                order: 1
            DLPanel {
                width: parent.width
                height: 258
                title: qsTr("Souls a lo largo de la partida")
                subtitle: (screen.d.durationText || "") + (screen.d.ratingLabel ? ("  ·  " + qsTr("Nota: ") + screen.d.ratingGrade + " · " + screen.d.ratingScore + " · " + screen.d.ratingLabel) : "")
                icon: "soul"

                DLSparkline {
                    visible: screen.d.hasTimeline === true
                    anchors.fill: parent
                    points: screen.timelinePoints()
                    lineColor: Theme.souls
                    fixedMin: 0
                    decimals: 0
                    labelStart: "0:00"
                    labelEnd: screen.compactClock(screen.d.durationS || 0)
                }
                Text {
                    visible: !screen.d.hasTimeline
                    anchors.centerIn: parent
                    width: parent.width * 0.8
                    horizontalAlignment: Text.AlignHCenter
                    wrapMode: Text.WordWrap
                    text: qsTr("La API no devolvió la línea de tiempo de esta partida. Prueba a reintentar más tarde.")
                    color: Theme.textDim
                    font.family: Theme.fBody
                    font.pixelSize: Theme.fsBody
                }
            }
            }

            // ---------------- dano + estadisticas
            DLEntrance {
                id: damageIn
                width: parent.width
                height: 262
                order: 2
            Row {
                width: parent.width
                height: 262
                spacing: 14

                DLPanel {
                    width: Math.round((parent.width - 14) * 0.5)
                    height: 262
                    title: qsTr("Daño")
                    subtitle: qsTr("al final de la partida")
                    icon: "burst"

                    Column {
                        width: parent.width
                        spacing: 8
                        Repeater {
                            model: screen.d.damage || []
                            Item {
                                width: parent.width
                                height: 26
                                Text {
                                    x: 0
                                    width: 136
                                    anchors.verticalCenter: parent.verticalCenter
                                    text: modelData.label
                                    color: Theme.textDim
                                    font.family: Theme.fBody
                                    font.pixelSize: 13
                                    elide: Text.ElideRight
                                }
                                Rectangle {
                                    id: track
                                    x: 144
                                    anchors.verticalCenter: parent.verticalCenter
                                    width: parent.width - 144 - 78
                                    height: 12
                                    color: Theme.alpha(Theme.bg0, 0.7)
                                    border.color: Theme.alpha(Theme.brass, 0.25)
                                    border.width: 1
                                    property bool entered: false
                                    Component.onCompleted: Qt.callLater(function() { track.entered = true })
                                    Rectangle {
                                        width: Math.max(2, (track.width - 2) * (modelData.ratio || 0)) * (track.entered ? 1 : 0)
                                        height: parent.height - 2
                                        y: 1
                                        color: index === 0 ? Theme.teamKing : Theme.mix(Theme.brass, Theme.accent, 0.5)
                                        opacity: index === 0 ? 0.95 : 0.75
                                        Behavior on width {
                                            enabled: Theme.motion
                                            NumberAnimation { duration: Theme.durReveal; easing.type: Easing.OutCubic }
                                        }
                                    }
                                }
                                Text {
                                    x: parent.width - 70
                                    width: 70
                                    anchors.verticalCenter: parent.verticalCenter
                                    horizontalAlignment: Text.AlignRight
                                    text: modelData.text
                                    color: Theme.text
                                    font.family: Theme.fNum
                                    font.weight: Font.DemiBold
                                    font.pixelSize: 19
                                }
                            }
                        }
                    }
                }

                DLPanel {
                    width: parent.width - Math.round((parent.width - 14) * 0.5) - 14
                    height: 262
                    title: qsTr("Estadísticas")
                    subtitle: qsTr("finales")
                    icon: "shield"

                    Grid {
                        id: extraGrid
                        width: parent.width
                        columns: 2
                        columnSpacing: 12
                        rowSpacing: 6
                        Repeater {
                            model: screen.d.extras || []
                            Item {
                                width: (extraGrid.width - 12) / 2
                                height: 34
                                Column {
                                    width: parent.width
                                    spacing: 0
                                    Text {
                                        width: parent.width
                                        text: String(modelData.label).toUpperCase()
                                        color: Theme.textDim
                                        font.family: Theme.fBody
                                        font.weight: Font.DemiBold
                                        font.pixelSize: 13
                                        font.letterSpacing: 0.6
                                        elide: Text.ElideRight
                                    }
                                    Text {
                                        text: modelData.text || "—"
                                        color: Theme.text
                                        font.family: Theme.fNum
                                        font.weight: Font.DemiBold
                                        font.pixelSize: 21
                                    }
                                }
                            }
                        }
                    }
                }
            }
            }

            // ---------------- build (objetos por categoria, con iconos actuales)
            DLEntrance {
                id: buildIn
                width: parent.width
                height: screen.buildPanelHeight
                order: 3
            DLPanel {
                width: parent.width
                height: screen.buildPanelHeight
                title: qsTr("Objetos")
                subtitle: screen.d.build && screen.d.build.count > 0
                    ? (screen.d.build.count + (screen.d.build.count === 1 ? qsTr(" objeto") : qsTr(" objetos"))) : ""
                icon: "diamond"

                Row {
                    id: buildRow
                    width: parent.width
                    height: parent.height
                    spacing: 20

                    Repeater {
                        model: screen.buildSlots
                        Item {
                            id: slotItem
                            readonly property string slotKey: modelData.key
                            width: (buildRow.width - Math.max(0, screen.buildSlots.length - 1) * 20) / Math.max(1, screen.buildSlots.length)
                            height: buildRow.height

                            Row {
                                id: slotHead
                                spacing: 8
                                DLIcon {
                                    name: screen.slotIcon(modelData.key)
                                    size: 16
                                    tint: screen.slotColor(modelData.key)
                                    anchors.verticalCenter: parent.verticalCenter
                                }
                                Text {
                                    text: screen.slotTitle(modelData.key).toUpperCase()
                                    color: Theme.text
                                    font.family: Theme.fBody
                                    font.weight: Font.DemiBold
                                    font.pixelSize: 14
                                    font.letterSpacing: 1.6
                                    anchors.verticalCenter: parent.verticalCenter
                                }
                                Text {
                                    text: modelData.totalText
                                    color: screen.slotColor(modelData.key)
                                    font.family: Theme.fNum
                                    font.weight: Font.DemiBold
                                    font.pixelSize: 17
                                    anchors.verticalCenter: parent.verticalCenter
                                }
                            }
                            Rectangle {
                                id: slotRule
                                anchors.top: slotHead.bottom
                                anchors.topMargin: 6
                                width: parent.width
                                height: 1
                                color: Theme.alpha(screen.slotColor(modelData.key), 0.45)
                            }
                            Column {
                                id: itemsCol
                                anchors.top: slotRule.bottom
                                anchors.topMargin: 8
                                width: parent.width
                                spacing: 4
                                Repeater {
                                    model: modelData.items
                                    Item {
                                        width: parent.width
                                        height: 32
                                        Rectangle {
                                            anchors.fill: parent
                                            color: itemMouse.containsMouse ? Theme.alpha(Theme.bg3, 0.7) : "transparent"
                                        }
                                        // icono actual del objeto (cache local; si falta, el diamante)
                                        Item {
                                            id: iconBox
                                            x: 2
                                            anchors.verticalCenter: parent.verticalCenter
                                            width: 30; height: 30
                                            Rectangle {
                                                anchors.fill: parent
                                                color: Theme.panelDeep
                                                border.color: Theme.alpha(screen.slotColor(slotItem.slotKey), 0.5)
                                                border.width: 1
                                            }
                                            Image {
                                                id: itemIcon
                                                anchors.fill: parent
                                                anchors.margins: 1
                                                source: modelData.icon || ""
                                                sourceSize.width: 60
                                                sourceSize.height: 60
                                                fillMode: Image.PreserveAspectFit
                                                asynchronous: true
                                                cache: true
                                                smooth: true
                                                visible: status === Image.Ready
                                            }
                                            DLIcon {
                                                visible: itemIcon.status !== Image.Ready
                                                anchors.centerIn: parent
                                                name: "diamond"
                                                size: 13
                                                tint: screen.slotColor(slotItem.slotKey)
                                            }
                                        }
                                        Column {
                                            anchors.left: iconBox.right
                                            anchors.leftMargin: 10
                                            anchors.right: itemMeta.left
                                            anchors.rightMargin: 8
                                            anchors.verticalCenter: parent.verticalCenter
                                            spacing: 0
                                            Text {
                                                width: parent.width
                                                text: modelData.name
                                                color: Theme.text
                                                font.family: Theme.fBody
                                                font.weight: Font.Medium
                                                font.pixelSize: 14
                                                elide: Text.ElideRight
                                            }
                                        }
                                        Text {
                                            id: itemMeta
                                            anchors.right: parent.right
                                            anchors.rightMargin: 4
                                            anchors.verticalCenter: parent.verticalCenter
                                            text: modelData.timeText + "  ·  " + modelData.costText
                                            color: Theme.textDim
                                            font.family: Theme.fNum
                                            font.pixelSize: 14
                                        }
                                        MouseArea {
                                            id: itemMouse
                                            anchors.fill: parent
                                            hoverEnabled: true
                                        }
                                    }
                                }
                            }
                        }
                    }

                    Text {
                        visible: screen.buildSlots.length === 0
                        width: parent.width
                        anchors.verticalCenter: parent.verticalCenter
                        horizontalAlignment: Text.AlignHCenter
                        wrapMode: Text.WordWrap
                        text: screen.d.build && screen.d.build.count > 0
                            ? qsTr("Esta partida no tiene objetos en el catálogo local.")
                            : qsTr("La API no devolvió las compras de esta partida. Se reintentará al volver a abrirla.")
                        color: Theme.textDim
                        font.family: Theme.fBody
                        font.pixelSize: Theme.fsBody
                    }
                }
            }
            }

            // ---------------- comparar jugadores
            DLEntrance {
                id: compareIn
                width: parent.width
                height: 240
                order: 4
            DLPanel {
                visible: screen.compareMode
                width: parent.width
                height: 240
                title: qsTr("Comparar jugadores")
                subtitle: screen.comparePlayer
                    ? (qsTr("Tú frente a ") + (screen.comparePlayer.playerName || ("#" + screen.comparePlayer.accountId)))
                    : qsTr("Elige un jugador en cualquiera de los equipos")
                icon: "users"

                Item {
                    anchors.fill: parent
                    readonly property var me: screen.myPlayer()
                    readonly property var other: screen.comparePlayer

                    Item {
                        id: cmpMe
                        x: 0; y: 0
                        width: (parent.width - 14) / 2
                        height: parent.height
                        Rectangle {
                            anchors.fill: parent
                            color: Theme.alpha(Theme.accent, 0.10)
                            border.color: Theme.alpha(Theme.accent, 0.4)
                            border.width: 1
                        }
                        Text {
                            x: 14; y: 8
                            width: parent.width - 28
                            text: cmpMe.parent.me ? (cmpMe.parent.me.playerName || qsTr("Tú")) : qsTr("Tú")
                            color: Theme.highlight
                            font.family: Theme.fBody
                            font.weight: Font.DemiBold
                            font.pixelSize: 16
                            elide: Text.ElideRight
                        }
                        Text {
                            x: 14; y: 32
                            width: parent.width - 28
                            text: cmpMe.parent.me
                                ? ((cmpMe.parent.me.heroName || "") + "  ·  " + cmpMe.parent.me.kdaText + " KDA  ·  " + cmpMe.parent.me.soulsText + " souls")
                                : qsTr("Sin datos")
                            color: Theme.textDim
                            font.family: Theme.fBody
                            font.pixelSize: 14
                            elide: Text.ElideRight
                        }
                    }

                    Item {
                        id: cmpOther
                        x: (parent.width - 14) / 2 + 14
                        y: 0
                        width: (parent.width - 14) / 2
                        height: parent.height
                        Rectangle {
                            anchors.fill: parent
                            color: Theme.alpha(Theme.gold, 0.08)
                            border.color: Theme.alpha(Theme.gold, 0.4)
                            border.width: 1
                        }
                        Text {
                            x: 14; y: 8
                            width: parent.width - 28
                            text: cmpOther.parent.other
                                ? (cmpOther.parent.other.playerName || ("#" + cmpOther.parent.other.accountId))
                                : qsTr("Ningún jugador seleccionado")
                            color: Theme.highlight
                            font.family: Theme.fBody
                            font.weight: Font.DemiBold
                            font.pixelSize: 16
                            elide: Text.ElideRight
                        }
                        Text {
                            x: 14; y: 32
                            width: parent.width - 28
                            text: cmpOther.parent.other
                                ? ((cmpOther.parent.other.heroName || "") + "  ·  " + cmpOther.parent.other.kdaText + " KDA  ·  " + cmpOther.parent.other.soulsText + " souls")
                                : qsTr("Usa el modo Comparar y pulsa una fila del equipo")
                            color: Theme.textDim
                            font.family: Theme.fBody
                            font.pixelSize: 14
                            elide: Text.ElideRight
                        }
                        DLButton {
                            x: 14; y: 60
                            compact: true
                            icon: "user"
                            text: qsTr("Ver perfil")
                            visible: cmpOther.parent.other ? cmpOther.parent.other.accountId > 0 : false
                            enabled: visible && cmpOther.parent.other ? cmpOther.parent.other.accountId !== App.player : false
                            onClicked: {
                                var acc = cmpOther.parent.other.accountId
                                screen.compareMode = false
                                screen.comparePlayer = null
                                App.openPlayer(acc)
                            }
                        }
                    }
                }
            }
            }

            // ---------------- nota y etiquetas de la partida
            DLEntrance {
                id: notesIn
                width: parent.width
                height: 226
                order: 4
            DLPanel {
                width: parent.width
                height: 226
                title: qsTr("Nota y etiquetas")
                subtitle: qsTr("Nota privada y etiquetas para filtrar en el Historial")
                icon: "folder"

                Column {
                    width: parent.width
                    spacing: 10
                    Row {
                        width: parent.width
                        height: Theme.controlH
                        spacing: 10
                        DLTextField {
                            id: noteField
                            width: Math.round((parent.width - saveNoteBtn.width - 20) * 0.55)
                            height: Theme.controlH
                            placeholder: qsTr("Nota de la partida")
                            text: Detail.noteText
                            onTextEdited: (value) => Detail.setNoteText(value)
                        }
                        DLTextField {
                            width: parent.width - noteField.width - saveNoteBtn.width - 20
                            height: Theme.controlH
                            placeholder: qsTr("Etiquetas (separadas por coma)")
                            text: Detail.tagsText
                            onTextEdited: (value) => Detail.setTagsText(value)
                        }
                        DLButton {
                            id: saveNoteBtn
                            height: Theme.controlH
                            compact: true
                            icon: "diamond"
                            text: Detail.noteBusy ? qsTr("Guardando…") : qsTr("Guardar nota")
                            enabled: !Detail.noteBusy && screen.ready
                            onClicked: Detail.saveNote()
                        }
                    }
                    DLButton {
                        compact: true
                        icon: "download"
                        text: qsTr("Compartir tarjeta PNG")
                        enabled: screen.ready
                        onClicked: Detail.shareCard()
                    }
                }
            }
            }

            // ---------------- Hidden King vs Archmother (degradado por equipo)
            DLEntrance {
                id: teamsIn
                width: parent.width
                height: 74 + 20 + 380
                order: 5
            DLPanel {
                width: parent.width
                height: 74 + 20 + 380
                title: screen.d.winningTeam !== ""
                    ? (screen.teams.length >= 2 ? screen.teams[0].title + " vs " + screen.teams[1].title : "")
                    : qsTr("Equipos")
                subtitle: screen.d.hasTeams
                    ? (screen.d.amberKills + " — " + screen.d.sapphireKills + " " + qsTr("bajas"))
                    : ""
                icon: "swords"

                Row {
                    id: teamsRow
                    width: parent.width
                    height: 380
                    spacing: 16

                    Repeater {
                        model: screen.teams
                        Rectangle {
                            id: teamCol
                            readonly property color tint: modelData.color || Theme.accent
                            readonly property string key: modelData.key || ""
                            readonly property var teamPlayers: modelData.players || []
                            readonly property string title: modelData.title || ""
                            readonly property int kills: modelData.kills || 0
                            readonly property bool teamWon: modelData.won === true
                            width: (teamsRow.width - 16) / 2
                            height: teamsRow.height
                            color: "transparent"

                            // fondo en degradado del color del equipo (como la version web)
                            Rectangle {
                                anchors.fill: parent
                                gradient: Gradient {
                                    orientation: Gradient.Horizontal
                                    GradientStop { position: 0.0; color: Theme.alpha(teamCol.tint, 0.28) }
                                    GradientStop { position: 0.55; color: Theme.alpha(teamCol.tint, 0.08) }
                                    GradientStop { position: 1.0; color: Theme.alpha(Theme.bg0, 0.0) }
                                }
                            }
                            Rectangle {
                                anchors.fill: parent
                                gradient: Gradient {
                                    GradientStop { position: 0.0; color: Theme.alpha(teamCol.tint, 0.14) }
                                    GradientStop { position: 0.35; color: "transparent" }
                                    GradientStop { position: 1.0; color: Theme.alpha(Theme.bg0, 0.55) }
                                }
                            }
                            // silueta del patron del equipo (Hidden King / Archmother)
                            DLAnimatedImage {
                                source: teamCol.key === "hidden-king"
                                    ? Theme.assetRoot + "teams/hidden-king.png"
                                    : Theme.assetRoot + "teams/archmother.png"
                                anchors.right: parent.right
                                anchors.rightMargin: 16
                                anchors.bottom: parent.bottom
                                anchors.bottomMargin: 4
                                height: parent.height * 0.96
                                width: height
                                fillMode: Image.PreserveAspectFit
                                hAlign: Image.AlignRight
                                vAlign: Image.AlignBottom
                                opacity: teamCol.key === "hidden-king" ? 0.46 : 0.42
                                breathe: true
                                floatMotion: true
                            }
                            Rectangle {
                                anchors.left: parent.left; anchors.top: parent.top
                                width: 3; height: parent.height
                                color: teamCol.tint
                                opacity: 0.85
                            }
                            Rectangle {
                                anchors.right: parent.right; anchors.top: parent.top; anchors.bottom: parent.bottom
                                width: 1
                                color: Theme.alpha(teamCol.tint, 0.22)
                            }

                            Item {
                                id: teamHead
                                x: 16; y: 10
                                width: parent.width - 28
                                height: 42
                                Rectangle {
                                    x: 0
                                    width: 11; height: 11; rotation: 45
                                    color: teamCol.tint
                                    anchors.verticalCenter: parent.verticalCenter
                                }
                                Text {
                                    id: teamName
                                    x: 22
                                    text: teamCol.title.toUpperCase()
                                    color: Theme.mix(teamCol.tint, Theme.highlight, 0.35)
                                    font.family: Theme.fDisplay
                                    font.pixelSize: 27
                                    font.letterSpacing: 1.8
                                    anchors.verticalCenter: parent.verticalCenter
                                }
                                Text {
                                    x: teamName.x + teamName.width + 12
                                    text: String(teamCol.kills)
                                    color: Theme.text
                                    font.family: Theme.fNum
                                    font.weight: Font.Bold
                                    font.pixelSize: 28
                                    anchors.verticalCenter: parent.verticalCenter
                                }
                                Rectangle {
                                    visible: teamCol.teamWon
                                    anchors.right: parent.right
                                    anchors.verticalCenter: parent.verticalCenter
                                    width: winLabel.width + 16
                                    height: 26
                                    color: Theme.alpha(Theme.win, 0.2)
                                    border.color: Theme.alpha(Theme.win, 0.7)
                                    border.width: 1
                                    Text {
                                        id: winLabel
                                        anchors.centerIn: parent
                                        text: qsTr("VICTORIA").toUpperCase()
                                        color: Theme.winLight
                                        font.family: Theme.fBody
                                        font.weight: Font.Bold
                                        font.pixelSize: 14
                                        font.letterSpacing: 1.6
                                    }
                                }
                            }
                            Rectangle {
                                anchors.top: teamHead.bottom
                                anchors.topMargin: 8
                                x: 16
                                width: parent.width - 28
                                height: 1
                                color: Theme.alpha(teamCol.tint, 0.55)
                            }

                            Repeater {
                                model: teamCol.teamPlayers
                                Item {
                                    id: member
                                    x: 16
                                    y: 62 + index * 53
                                    width: teamCol.width - 28
                                    height: 53
                                    readonly property bool hot: memberMouse.containsMouse
                                    readonly property bool clickable: (modelData.accountId > 0 && modelData.accountId !== App.player) || screen.compareMode
                                    readonly property bool compared: screen.comparePlayer ? screen.comparePlayer.accountId === modelData.accountId : false

                                    Rectangle {
                                        anchors.fill: parent
                                        color: modelData.isPlayer
                                            ? Theme.alpha(Theme.accent, 0.16)
                                            : (member.compared ? Theme.alpha(Theme.gold, 0.20)
                                            : (member.hot && member.clickable ? Theme.alpha(Theme.highlight, 0.07) : "transparent"))
                                        border.color: member.compared ? Theme.gold
                                            : Theme.alpha(Theme.text, member.hot && member.clickable ? 0.22 : 0.06)
                                        border.width: member.compared ? 2 : 1
                                        Behavior on color {
                                            enabled: Theme.motion
                                            ColorAnimation { duration: Theme.durFast }
                                        }
                                        Behavior on border.color {
                                            enabled: Theme.motion
                                            ColorAnimation { duration: Theme.durFast }
                                        }
                                    }
                                    Rectangle {
                                        visible: modelData.isPlayer
                                        width: 3; height: parent.height
                                        color: Theme.highlight
                                    }
                                    // avatar de Steam (recortado en circulo)
                                    DLAvatar {
                                        x: 12
                                        anchors.verticalCenter: parent.verticalCenter
                                        size: 34
                                        source: App.privacyMode ? "" : (modelData.avatar || "")
                                        ringColor: modelData.isPlayer ? Theme.highlight : teamCol.tint
                                        ringWidth: 1.6
                                    }
                                    DLHeroPlate {
                                        x: 56
                                        anchors.verticalCenter: parent.verticalCenter
                                        size: 40
                                        showTick: false
                                        art: modelData.art || ""
                                        heroName: modelData.heroName || "?"
                                        accent: modelData.accent || Theme.accent
                                    }
                                    // icono de heroe (wiki) como sello sobre la placa
                                    Image {
                                        x: 82
                                        y: 27
                                        width: 18; height: 18
                                        source: modelData.icon || ""
                                        visible: modelData.icon !== undefined && modelData.icon !== "" && status === Image.Ready
                                        sourceSize.width: 36
                                        sourceSize.height: 36
                                        fillMode: Image.PreserveAspectFit
                                        asynchronous: true
                                        cache: true
                                        smooth: true
                                    }
                                    Column {
                                        x: 108
                                        width: parent.width - 108 - 176
                                        anchors.verticalCenter: parent.verticalCenter
                                        spacing: 0
                                        Text {
                                            width: parent.width
                                            text: App.maskName(modelData.playerName || ("#" + modelData.accountId))
                                            color: modelData.isPlayer ? Theme.highlight : (member.hot && member.clickable ? Theme.highlight : Theme.text)
                                            font.family: Theme.fBody
                                            font.weight: Font.DemiBold
                                            font.pixelSize: 16
                                            elide: Text.ElideRight
                                        }
                                        Text {
                                            width: parent.width
                                            text: (modelData.heroName || "") + (modelData.isPlayer ? "  ·  " + qsTr("Tú") : "")
                                            color: Theme.textDim
                                            font.family: Theme.fBody
                                            font.pixelSize: 14
                                            elide: Text.ElideRight
                                        }
                                    }
                                    Text {
                                        anchors.right: soulsText.left
                                        anchors.rightMargin: 12
                                        anchors.verticalCenter: parent.verticalCenter
                                        text: modelData.kdaText || (modelData.kills + " / " + modelData.deaths + " / " + modelData.assists)
                                        color: Theme.textDim
                                        font.family: Theme.fNum
                                        font.pixelSize: 18
                                    }
                                    Text {
                                        id: soulsText
                                        anchors.right: parent.right
                                        anchors.rightMargin: 8
                                        width: 70
                                        horizontalAlignment: Text.AlignRight
                                        anchors.verticalCenter: parent.verticalCenter
                                        text: modelData.soulsText || "—"
                                        color: Theme.souls
                                        font.family: Theme.fNum
                                        font.weight: Font.Medium
                                        font.pixelSize: 19
                                    }
                                    MouseArea {
                                        id: memberMouse
                                        anchors.fill: parent
                                        hoverEnabled: true
                                        cursorShape: member.clickable ? Qt.PointingHandCursor : Qt.ArrowCursor
                                        onClicked: screen.openMember(modelData)
                                    }
                                }
                            }
                        }
                    }
                }
                Text {
                    visible: !screen.d.hasTeams
                    anchors.centerIn: parent
                    width: parent.width * 0.8
                    horizontalAlignment: Text.AlignHCenter
                    wrapMode: Text.WordWrap
                    text: qsTr("La API no devolvió la lista de jugadores de esta partida.")
                    color: Theme.textDim
                    font.family: Theme.fBody
                    font.pixelSize: Theme.fsBody
                }
            }
            }
        }
    }
}
