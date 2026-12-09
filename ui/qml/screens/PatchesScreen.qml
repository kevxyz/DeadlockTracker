import QtQuick
import Deadlock 1.0
import "../theme"
import "../components"

// Pantalla 6: Parches. Ultimos 5 parches oficiales: quien sube y quien baja de un vistazo.
Item {
    id: screen
    property int screenIndex: 5
    property string heroKey: ""
    Component.onCompleted: Patches.enter()

    readonly property bool ready: Patches.state === "ready"
    readonly property var patch: Patches.selected || ({})
    readonly property var buffHeroes: screen.patch.buffHeroes || []
    readonly property var nerfHeroes: screen.patch.nerfHeroes || []
    readonly property var otherHeroes: screen.patch.otherHeroes || []
    readonly property int heroCount: screen.patch.heroCount || 0
    readonly property bool detailIsHero: screen.heroCount > 0
    readonly property var activeHero: {
        var list = screen.patch.heroes || []
        for (var i = 0; i < list.length; i++) {
            if (String(list[i].key || "") === screen.heroKey) return list[i]
        }
        return list.length > 0 ? list[0] : ({})
    }
    readonly property var activeLines: screen.detailIsHero
        ? ((screen.activeHero && screen.activeHero.changes) || [])
        : (screen.patch.generalChanges || [])
    readonly property string activeTone: screen.detailIsHero
        ? String(screen.activeHero.tone || "adjust") : "adjust"

    onPatchChanged: screen.heroKey = ""

    function toneColor(tone) {
        if (tone === "buff") return Theme.win
        if (tone === "nerf") return Theme.lossLight
        if (tone === "mixed") return Theme.gold
        if (tone === "fix") return Theme.textDim
        return Theme.accent
    }
    function kindColor(kind) {
        if (kind === "buff") return Theme.win
        if (kind === "nerf") return Theme.lossLight
        if (kind === "fix") return Theme.textDim
        return Theme.gold
    }
    function toneIcon(tone) {
        if (tone === "buff") return "arrow-up"
        if (tone === "nerf") return "arrow-down"
        if (tone === "fix") return "check"
        return "swap"
    }
    function toneLabel(tone) {
        if (tone === "buff") return qsTr("Mejorado")
        if (tone === "nerf") return qsTr("Nerfeado")
        if (tone === "mixed") return qsTr("Mixto")
        if (tone === "fix") return qsTr("Arreglo")
        return qsTr("Ajuste")
    }
    function patchTint(p) {
        if (!p) return Theme.accent
        var b = p.buffs || 0
        var n = p.nerfs || 0
        if (b > n) return Theme.win
        if (n > b) return Theme.lossLight
        return Theme.gold
    }

    // ------------------------------------------------------------- cabecera
    DLPageHeader {
        id: header
        x: Theme.pagePad
        y: 16
        width: parent.width - Theme.pagePad * 2
        height: 92
        index: "06"
        kicker: "Deadlock Tracker"
        title: qsTr("Parches")
        subtitle: qsTr("Últimos 5 parches oficiales: quién sube y quién baja")
        DLButton {
            compact: true
            icon: "refresh"
            text: qsTr("Actualizar")
            busy: Patches.busy
            onClicked: Patches.refresh()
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
        visible: !screen.ready
        state: Patches.state === "idle" ? "loading" : Patches.state
        message: Patches.state === "empty" ? qsTr("No hay parches con cambios disponibles ahora mismo.")
            : Patches.state === "offline" ? qsTr("No se pudo conectar con las notas de parche.")
            : Patches.errorText
        showButton: Patches.state === "error" || Patches.state === "offline" || Patches.state === "empty"
        onAction: Patches.reload()
    }

    // ------------------------------------------------------------- contenido
    Item {
        id: bodyRoot
        visible: screen.ready
        anchors.top: header.bottom
        anchors.topMargin: 6
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        anchors.leftMargin: Theme.pagePad
        anchors.rightMargin: Theme.pagePad
        anchors.bottomMargin: 12

        // selector de los ultimos 5 parches
        Row {
            id: patchTabs
            x: 0; y: 0
            width: parent.width
            height: 60
            spacing: 10
            Repeater {
                model: Patches.patches
                Item {
                    id: tab
                    readonly property bool active: index === Patches.selectedIndex
                    readonly property bool hovered: tabMouse.containsMouse
                    readonly property color tint: screen.patchTint(modelData)
                    width: (patchTabs.width - 10 * Math.max(0, Patches.patches.length - 1)) / Math.max(1, Patches.patches.length)
                    height: 60

                    DLSurface {
                        anchors.fill: parent
                        corner: Theme.radius
                        highlighted: tab.active
                        showAccent: true
                        accent: tab.tint
                        fillTop: tab.active ? Theme.alpha(tab.tint, 0.26) : (tab.hovered ? Theme.bg3 : Theme.panel)
                        fillBottom: tab.active ? Theme.panel : Theme.panelDeep
                    }
                    Column {
                        anchors.left: parent.left
                        anchors.leftMargin: 12
                        anchors.right: parent.right
                        anchors.rightMargin: 10
                        anchors.verticalCenter: parent.verticalCenter
                        spacing: 2
                        Text {
                            width: parent.width
                            text: String(modelData.dateText || "")
                            color: tab.active ? Theme.highlight : tab.tint
                            font.family: Theme.fNum
                            font.weight: Font.Bold
                            font.pixelSize: 19
                            font.letterSpacing: 0.6
                            elide: Text.ElideRight
                        }
                        Text {
                            width: parent.width
                            text: String(modelData.name || "").toUpperCase()
                            color: tab.active ? Theme.text : Theme.textDim
                            font.family: Theme.fBody
                            font.weight: Font.DemiBold
                            font.pixelSize: 12
                            font.letterSpacing: 1.2
                            elide: Text.ElideRight
                        }
                    }
                    MouseArea {
                        id: tabMouse
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: Patches.selectPatch(index)
                    }
                }
            }
        }

        // resumen del parche seleccionado
        Row {
            id: summaryRow
            x: 0
            y: patchTabs.y + patchTabs.height + 10
            height: 30
            spacing: 8
            DLPatchStat { icon: "arrow-up"; tint: Theme.win; value: screen.patch.buffs || 0; label: qsTr("buffs") }
            DLPatchStat { icon: "arrow-down"; tint: Theme.lossLight; value: screen.patch.nerfs || 0; label: qsTr("nerfs") }
            DLPatchStat { icon: "swap"; tint: Theme.gold; value: screen.patch.adjusts || 0; label: qsTr("ajustes") }
            DLPatchStat { icon: "check"; tint: Theme.textDim; value: screen.patch.fixes || 0; label: qsTr("arreglos") }
            DLPatchStat { icon: "users"; tint: Theme.accent; value: screen.heroCount; label: qsTr("héroes") }
        }

        Item {
            id: mainRow
            x: 0
            y: summaryRow.y + summaryRow.height + 12
            width: parent.width
            height: parent.height - y

            // ------------------------------------------------- grilla de heroes
            Flickable {
                id: gridFlick
                x: 0; y: 0
                width: mainRow.width - detail.width - 14
                height: mainRow.height
                clip: true
                contentWidth: width
                contentHeight: gridCol.height
                boundsBehavior: Flickable.StopAtBounds

                Column {
                    id: gridCol
                    width: parent.width
                    spacing: 16

                    // mejorados
                    Column {
                        visible: screen.buffHeroes.length > 0
                        width: parent.width
                        spacing: 8
                        Row {
                            height: 22
                            spacing: 8
                            DLIcon {
                                name: "arrow-up"
                                size: 16
                                tint: Theme.win
                                anchors.verticalCenter: parent.verticalCenter
                            }
                            Text {
                                text: qsTr("Mejorados").toUpperCase() + " · " + screen.buffHeroes.length
                                color: Theme.win
                                font.family: Theme.fBody
                                font.weight: Font.Bold
                                font.pixelSize: 13
                                font.letterSpacing: 1.8
                                anchors.verticalCenter: parent.verticalCenter
                            }
                        }
                        Flow {
                            width: parent.width
                            spacing: 10
                            Repeater {
                                model: screen.buffHeroes
