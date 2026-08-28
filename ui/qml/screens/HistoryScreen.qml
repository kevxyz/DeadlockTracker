import QtQuick
import Deadlock 1.0
import QtQuick.Controls
import "../theme"
import "../components"

// Pantalla 2: Historial. Lista virtualizada paginada desde SQLite con filtros, busqueda
// y filas con resultado en degradado (verde/rojo), heroe grande y modo de partida.
// El detalle de una partida se abre aqui mismo (App.openMatch / App.closeMatch).
Item {
    id: screen
    property int screenIndex: 1
    readonly property bool detailOpen: App.selectedMatchId > 0
    Component.onCompleted: History.enter()

    // Auto-scroll solo en modo benchmark (desktop_app.py --benchmark): recorre la lista mientras carga paginas.
    Timer {
        running: App.benchScrolling && History.state === "ready" && !screen.detailOpen
        interval: 16
        repeat: true
        property real dir: 1
        onTriggered: {
            var maxY = Math.max(0, list.contentHeight - list.height)
            var next = list.contentY + 28 * dir
            if (next >= maxY) { dir = -dir; next = maxY }
            if (next <= 0) { dir = -dir; next = 0 }
            list.contentY = next
            if (list.atYEnd) History.loadMore()
        }
    }

    // ------------------------------------------------------------- detalle de partida (dentro de Historial)
    Loader {
        id: detailLoader
        anchors.fill: parent
        visible: screen.detailOpen
        active: screen.detailOpen
        source: "DetailScreen.qml"
        onLoaded: if (item && Theme.motion) { detailFade.from = 0; detailFade.to = 1; detailFade.restart() }
    }
    OpacityAnimator {
        id: detailFade
        target: detailLoader.item
        duration: Theme.durBase
        easing.type: Easing.OutCubic
    }

    // ------------------------------------------------------------- lista del historial
    Item {
        id: listPage
        anchors.fill: parent
        visible: !screen.detailOpen

        // ------------------------------------------------------------- cabecera
        DLPageHeader {
            id: header
            x: Theme.pagePad
            y: 16
            width: parent.width - Theme.pagePad * 2
            height: 92
            index: "02"
            kicker: "Deadlock Tracker"
            title: qsTr("Historial")
            subtitle: qsTr("Todas tus partidas guardadas, con filtros y búsqueda")

            Text {
                anchors.bottom: parent.bottom
                anchors.bottomMargin: 2
                text: History.totalText
                color: Theme.accent
                font.family: Theme.fNum
                font.weight: Font.Bold
                font.pixelSize: 26
                font.letterSpacing: 0.6
            }
        }

        // ------------------------------------------------------------- filtros (barra plana, sin tarjeta)
        Item {
            id: filters
            x: Theme.pagePad
            y: header.y + header.height + 6
            width: parent.width - Theme.pagePad * 2
            height: 64

            Rectangle {
                anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top
                height: 1
                color: Theme.alpha(Theme.brass, 0.35)
            }
            Rectangle {
                x: 0; anchors.top: parent.top
                width: 38; height: 1
                color: Theme.accent
            }
            Rectangle {
                anchors.left: parent.left; anchors.right: parent.right; anchors.bottom: parent.bottom
                height: 1
                color: Theme.alpha(Theme.brass, 0.22)
            }

            Flow {
                id: flow
                anchors.verticalCenter: parent.verticalCenter
                width: parent.width
                spacing: 10

                DLTextField {
                    id: searchField
                    width: 196; height: Theme.controlH
                    icon: "search"
                    placeholder: qsTr("Buscar héroe o jugador…")
                    text: History.searchText
                    onTextEdited: (value) => History.setSearchText(value)
                }
                DLSelect {
                    width: 186
                    options: History.heroOptions
                    currentIndex: History.heroIndex
                    onActivated: (index) => History.setHeroIndex(index)
                }
                DLSelect {
                    width: 124
                    options: History.resultOptions
                    currentIndex: History.resultIndex
                    onActivated: (index) => History.setResultIndex(index)
                }
                DLSelect {
                    width: 158
                    options: History.modeOptions
                    currentIndex: History.modeIndex
                    onActivated: (index) => History.setModeIndex(index)
                }
                DLSelect {
                    width: 148
                    options: History.daysOptions
                    currentIndex: History.daysIndex
                    onActivated: (index) => History.setDaysIndex(index)
                }
                DLSelect {
                    width: 158
                    options: History.sortOptions
                    currentIndex: History.sortIndex
                    onActivated: (index) => History.setSortIndex(index)
                }
                DLButton {
                    height: Theme.controlH
                    visible: History.hasFilters
                    text: qsTr("Limpiar")
                    icon: "close"
                    compact: true
                    onClicked: {
                        searchField.text = ""
                        History.clearFilters()
                    }
                }
            }
        }

        // ------------------------------------------------------------- leyenda de columnas
        Row {
            id: legend
            visible: History.state === "ready"
            x: list.x + list.width - 44 - width
            y: filters.y + filters.height + 8
            spacing: 10
            Text { width: 100; horizontalAlignment: Text.AlignRight; text: qsTr("K / D / A"); color: Theme.textMute; font.family: Theme.fBody; font.weight: Font.DemiBold; font.pixelSize: 13; font.letterSpacing: 1.0; font.capitalization: Font.AllUppercase }
            Text { width: 70; horizontalAlignment: Text.AlignRight; text: qsTr("KDA"); color: Theme.textMute; font.family: Theme.fBody; font.weight: Font.DemiBold; font.pixelSize: 13; font.letterSpacing: 1.0; font.capitalization: Font.AllUppercase }
            Text { width: 90; horizontalAlignment: Text.AlignRight; text: qsTr("Souls"); color: Theme.textMute; font.family: Theme.fBody; font.weight: Font.DemiBold; font.pixelSize: 13; font.letterSpacing: 1.0; font.capitalization: Font.AllUppercase }
            Text { width: 74; horizontalAlignment: Text.AlignRight; text: qsTr("Duración"); color: Theme.textMute; font.family: Theme.fBody; font.weight: Font.DemiBold; font.pixelSize: 13; font.letterSpacing: 1.0; font.capitalization: Font.AllUppercase }
        }

        // ------------------------------------------------------------- estados
        DLStateView {
            anchors.top: filters.bottom
            anchors.topMargin: 26
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.bottom: parent.bottom
            anchors.leftMargin: Theme.pagePad
            anchors.rightMargin: Theme.pagePad
            anchors.bottomMargin: 14
            visible: History.state !== "ready"
            state: History.state
            title: History.state === "empty" && History.hasFilters ? qsTr("Sin resultados") : ""
            message: History.state === "empty"
                ? (History.hasFilters ? qsTr("Ninguna partida coincide con estos filtros.") : qsTr("No hay partidas guardadas. Sincroniza desde Ajustes o con el botón de actualizar."))
                : History.state === "offline" ? qsTr("No se pudo consultar la base local. Revisa tu conexión.") : History.errorText
            buttonText: History.state === "empty" && History.hasFilters ? qsTr("Limpiar filtros") : qsTr("Reintentar")
            showButton: !(History.state === "empty" && !History.hasFilters)
            onAction: {
                if (History.state === "empty" && History.hasFilters) {
                    searchField.text = ""
                    History.clearFilters()
                } else {
                    History.retry()
                }
            }
        }

        // ------------------------------------------------------------- lista virtualizada
        ListView {
            id: list
            visible: History.state === "ready"
            anchors.top: legend.visible ? legend.bottom : filters.bottom
            anchors.topMargin: legend.visible ? 6 : 12
            anchors.left: parent.left
            anchors.leftMargin: Theme.pagePad
            anchors.right: parent.right
            anchors.rightMargin: Theme.pagePad
            anchors.bottom: parent.bottom
            anchors.bottomMargin: 12
            clip: true
            model: History.model
            reuseItems: true
            cacheBuffer: 800
            spacing: 0
            boundsBehavior: Flickable.StopAtBounds
            activeFocusOnTab: true
            Accessible.role: Accessible.List
            Accessible.name: qsTr("Lista de partidas")
            Keys.onReturnPressed: openCurrent()
            Keys.onEnterPressed: openCurrent()
            onCurrentIndexChanged: if (currentIndex >= 0) positionViewAtIndex(currentIndex, ListView.Contain)

            function openCurrent() {
                var it = itemAtIndex(currentIndex)
                if (it && it.matchId) App.openMatch(it.matchId)
            }

            ScrollBar.vertical: ScrollBar {
                policy: ScrollBar.AsNeeded
                contentItem: Rectangle { implicitWidth: 6; color: Theme.alpha(Theme.accent, 0.55) }
                background: Item { implicitWidth: 6 }
            }

            onAtYEndChanged: if (atYEnd) History.loadMore()
            onMovementEnded: if (atYEnd) History.loadMore()
            onVisibleChanged: if (visible && Theme.motion) listIn.restart()
            OpacityAnimator {
                id: listIn
                target: list
                from: 0
                to: 1
                duration: Theme.durBase
                easing.type: Easing.OutCubic
            }
            delegate: Item {
                id: row
                required property int index
                required property int matchId
                required property string heroName
                required property string art
                required property color accent
                required property int won
                required property string resultText
                required property string modeLabel
                required property string modeKey
                required property string dateText
                required property string timeText
