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
            kicker: "Deadlock Tracker"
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
                        spacing: 10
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
