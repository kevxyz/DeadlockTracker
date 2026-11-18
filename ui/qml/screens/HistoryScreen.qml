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
            height: 116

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
                DLSelect {
                    width: 168
                    options: History.tagOptions
                    currentIndex: History.tagIndex
                    onActivated: (index) => History.setTagIndex(index)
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
                DLSelect {
                    width: 168
                    options: History.savedOptions
                    currentIndex: -1
                    placeholder: qsTr("Filtros guardados")
                    onActivated: (index) => History.applySavedFilter(History.savedOptions[index].value)
                }
                DLTextField {
                    id: filterName
                    width: 168; height: Theme.controlH
                    placeholder: qsTr("Nombre del filtro")
                    onAccepted: {
                        History.saveCurrentFilter(filterName.text)
                        filterName.text = ""
                    }
                }
                DLButton {
                    height: Theme.controlH
                    compact: true
                    icon: "diamond"
                    text: qsTr("Guardar filtro")
                    onClicked: {
                        History.saveCurrentFilter(filterName.text)
                        filterName.text = ""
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
                required property int kills
                required property int deaths
                required property int assists
                required property string kdaText
                required property string soulsText
                required property string durationText
                required property int abandoned
                required property int ratingScore
                required property string ratingGrade

                width: list.width
                height: Theme.compact ? 104 : 120
                readonly property bool hovered: rowMouse.containsMouse
                readonly property color resultTint: row.won === 1 ? Theme.win : (row.won === 0 ? Theme.loss : Theme.textDim)
                readonly property color resultBright: row.won === 1 ? Theme.winLight : (row.won === 0 ? Theme.lossLight : Theme.textDim)
                readonly property color modeTint: row.modeKey === "ranked" ? Theme.gold
                    : (row.modeKey === "normal" ? Theme.accent
                    : (row.modeKey === "brawl" ? Theme.spirit : Theme.textDim))

                // fondo: degradado grande del resultado (verde victoria / rojo derrota)
                Rectangle {
                    anchors.fill: parent
                    gradient: Gradient {
                        orientation: Gradient.Horizontal
                        GradientStop { position: 0.0; color: Theme.alpha(row.resultTint, row.hovered ? 0.36 : 0.26) }
                        GradientStop { position: 0.42; color: Theme.alpha(row.resultTint, row.hovered ? 0.17 : 0.11) }
                        GradientStop { position: 1.0; color: Theme.alpha(row.resultTint, row.hovered ? 0.06 : 0.025) }
                    }
                }
                // filete inferior
                Rectangle {
                    anchors.bottom: parent.bottom
                    width: parent.width; height: 1
                    color: Theme.alpha(Theme.text, row.hovered ? 0.16 : 0.07)
                }
                // barra de resultado a la izquierda
                Rectangle {
                    width: row.hovered ? 7 : 4
                    height: parent.height
                    color: row.resultTint
                    opacity: row.hovered ? 1.0 : 0.8
                    Behavior on width {
                        enabled: Theme.motion
                        NumberAnimation { duration: Theme.durFast; easing.type: Easing.OutCubic }
                    }
                }
                // foco de teclado
                Rectangle {
                    anchors.fill: parent
                    color: "transparent"
                    border.color: Theme.highlight
                    border.width: 2
                    visible: list.activeFocus && row.index === list.currentIndex
                    z: 5
                }
                Accessible.role: Accessible.ListItem
                Accessible.name: row.heroName + " · " + row.resultText + " · " + row.dateText
                Accessible.onPressAction: App.openMatch(row.matchId)

                // retrato grande del heroe, fundido hacia la derecha
                DLAnimatedImage {
                    id: heroArt
                    x: 92
                    anchors.top: parent.top
                    anchors.topMargin: Theme.compact ? -12 : -18
                    height: Theme.compact ? 130 : 150
                    width: height
                    source: row.art
                    sourceSizeH: 300
                    sourceSizeW: 300
                    fillMode: Image.PreserveAspectFit
                    hAlign: Image.AlignLeft
                    vAlign: Image.AlignTop
                    hovered: row.hovered
                    zoomOnHover: true
                    hoverScale: 1.04
                    opacity: row.hovered ? 0.78 : 0.62
                    visible: row.art !== ""
                    Behavior on opacity {
                        enabled: Theme.motion
                        NumberAnimation { duration: Theme.durFast }
                    }
                }
                Rectangle {
                    visible: heroArt.visible
                    x: 92
                    anchors.top: parent.top
                    anchors.topMargin: -1
                    width: 150; height: 150
                    gradient: Gradient {
                        orientation: Gradient.Horizontal
                        GradientStop { position: 0.0; color: Theme.alpha(Theme.bg0, 0.0) }
                        GradientStop { position: 0.62; color: Theme.alpha(Theme.bg0, 0.0) }
                        GradientStop { position: 0.86; color: Theme.alpha(Theme.bg0, 0.55) }
                        GradientStop { position: 1.0; color: Theme.alpha(Theme.bg0, 0.92) }
                    }
                }

                // bloque de resultado grande con degradado
                Rectangle {
                    x: 18
                    anchors.verticalCenter: parent.verticalCenter
                    width: 62; height: 86
                    scale: row.hovered ? 1.045 : 1.0
                    Behavior on scale {
                        enabled: Theme.motion
                        NumberAnimation { duration: Theme.durFast; easing.type: Easing.OutCubic }
                    }
                    gradient: Gradient {
                        GradientStop { position: 0.0; color: Theme.alpha(row.resultTint, row.hovered ? 0.62 : 0.5) }
                        GradientStop { position: 0.55; color: Theme.alpha(row.resultTint, 0.22) }
                        GradientStop { position: 1.0; color: Theme.alpha(row.resultTint, 0.06) }
                    }
                    Rectangle {
                        width: parent.width; height: 2
                        color: row.resultBright
                        opacity: 0.9
                    }
                    Rectangle {
                        anchors.bottom: parent.bottom
                        width: parent.width; height: 1
                        color: Theme.alpha(row.resultTint, 0.7)
                    }
                    Text {
                        anchors.centerIn: parent
                        anchors.verticalCenterOffset: 2
                        text: row.resultText
                        color: "#FFFFFF"
                        font.family: Theme.fNum
                        font.weight: Font.Bold
                        font.pixelSize: 46
                        style: Text.Outline
                        styleColor: Theme.alpha(row.resultTint, 0.85)
                    }
                }

                // ------------------------- identidad de la partida
                Item {
                    anchors.left: parent.left
                    anchors.leftMargin: 268
                    anchors.right: metrics.left
                    anchors.rightMargin: 16
                    anchors.verticalCenter: parent.verticalCenter
                    height: 86

                    Text {
                        id: heroLine
                        width: parent.width
                        y: 0
                        text: row.heroName + (row.abandoned === 1 ? "  ·  " + qsTr("abandonó") : "")
                        color: Theme.highlight
                        font.family: Theme.fDisplay
                        font.pixelSize: 28
                        font.letterSpacing: 1.2
                        elide: Text.ElideRight
                    }
                    Rectangle {
                        id: heroRule
                        y: 38
                        width: 48; height: 2
                        color: row.accent
                        opacity: 0.9
                    }
                    Row {
                        y: 42
                        spacing: 12

                        // modo de partida: Ranked / Normal / otro
                        Rectangle {
                            anchors.verticalCenter: parent.verticalCenter
                            height: 26
                            width: modeText.width + 20
                            color: Theme.alpha(row.modeTint, 0.16)
                            border.color: Theme.alpha(row.modeTint, 0.75)
                            border.width: 1
                            Text {
                                id: modeText
                                anchors.centerIn: parent
                                text: String(row.modeLabel || "").toUpperCase()
                                color: Theme.mix(row.modeTint, Theme.highlight, 0.45)
                                font.family: Theme.fBody
                                font.weight: Font.Bold
                                font.pixelSize: 13
                                font.letterSpacing: 1.4
                            }
                        }
                        // nota de la partida (anillo 0-100)
                        DLScoreRing {
                            anchors.verticalCenter: parent.verticalCenter
                            size: 42
                            value: row.ratingScore / 100
                            color: row.ratingScore >= 70 ? Theme.winLight : (row.ratingScore >= 55 ? Theme.gold : Theme.lossLight)
                            label: row.ratingGrade
                            sub: String(row.ratingScore)
                            labelSize: 15
                            subSize: 9
                            tickCount: 22
                        }
                        Text {
                            anchors.verticalCenter: parent.verticalCenter
                            text: row.dateText + "  ·  " + row.timeText
                            color: Theme.textDim
                            font.family: Theme.fBody
                            font.pixelSize: 14
                        }
                    }
                }

                Row {
                    id: metrics
                    anchors.right: parent.right
                    anchors.rightMargin: 42
                    anchors.verticalCenter: parent.verticalCenter
                    spacing: 10
                    Text {
                        width: 100
                        horizontalAlignment: Text.AlignRight
                        text: row.kills + " / " + row.deaths + " / " + row.assists
                        color: Theme.text
                        font.family: Theme.fNum
                        font.weight: Font.Medium
                        font.pixelSize: 21
                    }
                    Text {
                        width: 70
                        horizontalAlignment: Text.AlignRight
                        text: row.kdaText
                        color: row.resultBright
                        font.family: Theme.fNum
                        font.weight: Font.Bold
                        font.pixelSize: 25
                    }
                    Text {
                        width: 90
                        horizontalAlignment: Text.AlignRight
                        text: row.soulsText
                        color: Theme.souls
                        font.family: Theme.fNum
                        font.weight: Font.Medium
                        font.pixelSize: 20
                    }
                    Text {
                        width: 74
                        horizontalAlignment: Text.AlignRight
                        text: row.durationText
                        color: Theme.textDim
                        font.family: Theme.fNum
                        font.pixelSize: 18
                    }
                }
                DLIcon {
                    name: "chevron-right"
                    size: 16
                    tint: row.hovered ? Theme.accent : Theme.textMute
                    anchors.right: parent.right
                    anchors.rightMargin: 12
                    anchors.verticalCenter: parent.verticalCenter
                }
                MouseArea {
                    id: rowMouse
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    z: -1
                    onClicked: {
                        list.forceActiveFocus()
                        list.currentIndex = row.index
                        App.openMatch(row.matchId)
                    }
                }
            }
        }
    }
}
