import QtQuick
import Deadlock 1.0
import QtQuick.Controls
import "../theme"
import "../components"

// Pantalla 4: Heroes. Carteles de retrato con partidas, winrate y KDA por heroe.
// Clic en un heroe abre su ficha (estadisticas y ultimas partidas).
Item {
    id: screen
    property int screenIndex: 3
    property bool galleryOpen: false
    Component.onCompleted: Heroes.enter()

    readonly property var d: Heroes.data
    readonly property bool ready: Heroes.state === "ready"
    readonly property int shown: d && d.shown !== undefined ? d.shown : 0
    readonly property int total: d && d.total !== undefined ? d.total : 0

    // ------------------------------------------------------------- cabecera
    DLPageHeader {
        id: header
        x: Theme.pagePad
        y: 16
        width: parent.width - Theme.pagePad * 2
        height: 92
        index: "04"
        kicker: "Deadlock Ledger"
        title: qsTr("Héroes")
        subtitle: screen.galleryOpen
                  ? (Gallery.heroTotal + " " + qsTr("héroes") + "  ·  " + Gallery.itemTotal + " " + qsTr("objetos") + "  ·  " + qsTr("arte oficial de la API"))
                  : (screen.ready
                     ? (screen.shown + " / " + screen.total + " " + qsTr("héroes") + "  ·  " + qsTr("clic para ver la ficha"))
                     : qsTr("Todos los héroes que has jugado"))

        DLTextField {
            visible: !screen.galleryOpen
            width: 216
            height: 38
            icon: "search"
            placeholder: qsTr("Buscar héroe…")
            text: Heroes.searchText
            onTextEdited: (value) => Heroes.setSearchText(value)
        }
        DLSelect {
            visible: !screen.galleryOpen
            width: 160
            options: Heroes.minOptions
            currentIndex: Heroes.minIndex
            onActivated: (index) => Heroes.setMinIndex(index)
        }
        DLButton {
            compact: true
            icon: screen.galleryOpen ? "heroes" : "layers"
            text: screen.galleryOpen ? qsTr("Mis héroes") : qsTr("Galería")
            onClicked: screen.galleryOpen = !screen.galleryOpen
        }
    }

    // ------------------------------------------------------------- estados
    DLStateView {
        anchors.top: header.bottom
        anchors.topMargin: 12
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        anchors.leftMargin: Theme.pagePad
        anchors.rightMargin: Theme.pagePad
        anchors.bottomMargin: 16
        visible: Heroes.state !== "ready" && !screen.galleryOpen
        state: Heroes.state
        message: Heroes.state === "empty" ? qsTr("No hay héroes con partidas guardadas.")
            : Heroes.state === "offline" ? qsTr("No se pudo consultar la base local. Revisa tu conexión.") : Heroes.errorText
        onAction: Heroes.retry()
    }

    // ------------------------------------------------------------- pool de héroes
    DLPanel {
        id: poolPanel
        visible: screen.ready && !Heroes.detailOpen && !screen.galleryOpen
        anchors.top: header.bottom
        anchors.topMargin: 6
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.leftMargin: Theme.pagePad
        anchors.rightMargin: Theme.pagePad
        height: 156
        title: qsTr("Tu pool de héroes")
        subtitle: qsTr("profundidad, héroes cómodos y partidas fuera de pool")
        icon: "layers"

        Row {
            id: poolRow
            width: parent.width
            height: parent.height
            spacing: 14
            readonly property var pool: (screen.d && screen.d.pool) || ({})
            readonly property var best: (pool.comfort && pool.comfort.length > 0)
                ? pool.comfort[0] : (pool.topHero || ({ name: "?", games: 0 }))
            readonly property var weakHero: (pool.weak && pool.weak.length > 0) ? pool.weak[0] : null
            readonly property color bestTint: (best.accent && String(best.accent) !== "") ? best.accent : Theme.accent

            Rectangle {
                width: 58; height: 58
                anchors.verticalCenter: parent.verticalCenter
                radius: Theme.radius
                color: Theme.alpha(poolRow.bestTint, 0.14)
                border.width: 1
                border.color: Theme.alpha(poolRow.bestTint, 0.5)
                DLHeroPlate {
                    anchors.centerIn: parent
                    size: 52
                    showTick: false
                    art: poolRow.best.art || poolRow.best.icon || ""
                    heroName: poolRow.best.name || "?"
                    accent: poolRow.bestTint
                }
            }

            Column {
                width: parent.width - 58 - 240 - 28
                anchors.verticalCenter: parent.verticalCenter
                spacing: 5

                Text {
                    width: parent.width
                    maximumLineCount: 2
                    wrapMode: Text.WordWrap
                    elide: Text.ElideRight
                    text: poolRow.pool.verdict || ""
                    color: Theme.text
                    font.family: Theme.fBody
                    font.pixelSize: 14
                }
                Row {
                    spacing: 8
                    Rectangle {
                        height: 22
                        width: topChipText.width + 26
                        radius: 4
                        color: Theme.alpha(Theme.gold, 0.14)
                        border.width: 1
                        border.color: Theme.alpha(Theme.gold, 0.45)
                        DLIcon {
                            x: 6; anchors.verticalCenter: parent.verticalCenter
                            name: "spark"
                            size: 12
                            tint: Theme.gold
                        }
                        Text {
                            id: topChipText
                            x: 22
                            anchors.verticalCenter: parent.verticalCenter
                            text: qsTr("Principal: ") + (poolRow.pool.topShareText || "—")
                            color: Theme.gold
                            font.family: Theme.fBody
                            font.pixelSize: 13
                        }
                    }
                    Rectangle {
                        visible: poolRow.weakHero !== null
                        height: 22
                        width: weakChipText.width + 26
                        radius: 4
                        color: Theme.alpha(Theme.lossLight, 0.12)
                        border.width: 1
                        border.color: Theme.alpha(Theme.lossLight, 0.4)
                        DLIcon {
                            x: 6; anchors.verticalCenter: parent.verticalCenter
                            name: "alert"
                            size: 12
                            tint: Theme.lossLight
                        }
                        Text {
                            id: weakChipText
                            x: 22
                            anchors.verticalCenter: parent.verticalCenter
                            text: poolRow.weakHero !== null
                                ? (qsTr("Flaco: ") + poolRow.weakHero.name + " · " + poolRow.weakHero.winRateText) : ""
                            color: Theme.lossLight
                            font.family: Theme.fBody
                            font.pixelSize: 13
                        }
                    }
                }
            }

            Row {
                width: 240
                height: 58
                anchors.verticalCenter: parent.verticalCenter
                spacing: 8
                Repeater {
                    model: [
                        { icon: "layers", value: poolRow.pool.depth || 0, label: qsTr("Profundidad"), tint: Theme.accent },
                        { icon: "check", value: (poolRow.pool.comfort && poolRow.pool.comfort.length) || 0, label: qsTr("Cómodos"), tint: Theme.winLight },
                        { icon: "alert", value: poolRow.pool.offPoolGames || 0, label: qsTr("Fuera de pool"), tint: Theme.gold }
                    ]
                    Item {
                        width: (240 - 16) / 3
                        height: 54
                        Column {
                            anchors.centerIn: parent
                            spacing: 0
                            DLIcon {
                                anchors.horizontalCenter: parent.horizontalCenter
                                name: modelData.icon
                                size: 15
                                tint: modelData.tint
                            }
                            Text {
                                anchors.horizontalCenter: parent.horizontalCenter
                                text: String(modelData.value)
                                color: modelData.tint
                                font.family: Theme.fNum
                                font.weight: Font.Bold
                                font.pixelSize: 24
                            }
                            Text {
                                width: 74
                                anchors.horizontalCenter: parent.horizontalCenter
                                horizontalAlignment: Text.AlignHCenter
                                elide: Text.ElideRight
                                text: modelData.label
                                color: Theme.textDim
                                font.family: Theme.fBody
                                font.pixelSize: 12
                            }
                        }
                    }
                }
            }
        }
    }

    // ------------------------------------------------------------- rejilla de carteles
    GridView {
        id: grid
        visible: screen.ready && !Heroes.detailOpen && !screen.galleryOpen
        anchors.top: poolPanel.visible ? poolPanel.bottom : header.bottom
        anchors.topMargin: 6
        anchors.left: parent.left
        anchors.leftMargin: Theme.pagePad - 8
        anchors.right: parent.right
        anchors.rightMargin: Theme.pagePad - 8
        anchors.bottom: parent.bottom
        anchors.bottomMargin: 8
        clip: true
        reuseItems: true
        cacheBuffer: 900
        boundsBehavior: Flickable.StopAtBounds
        model: screen.d && screen.d.heroes ? screen.d.heroes : []
        readonly property int cols: Math.max(2, Math.floor(width / 236))
        cellWidth: width / cols
        cellHeight: 356
        ScrollBar.vertical: ScrollBar {
            policy: ScrollBar.AsNeeded
            contentItem: Rectangle { implicitWidth: 6; color: Theme.alpha(Theme.accent, 0.55) }
            background: Item { implicitWidth: 6 }
        }

        delegate: Item {
            id: cell
            required property int index
            required property int heroId
            required property string name
            required property string art
            required property color accent
            required property int games
            required property real winRate
            required property string winRateText
            required property string kdaText
            required property string kText
            required property string dText
            required property string aText
            required property string soulsText
            required property string masteryText
            required property real masteryProgress

            width: grid.cellWidth
            height: grid.cellHeight
            readonly property bool hovered: cellMouse.containsMouse

            // cartel (sin marco de tarjeta generico)
            DLEntrance {
                anchors.fill: parent
                order: cell.index
                Item {
                id: tile
                anchors.fill: parent
                anchors.margins: 8

                Rectangle {
                    anchors.fill: parent
                    gradient: Gradient {
                        GradientStop { position: 0.0; color: Theme.alpha(Theme.accentDeep, cell.hovered ? 0.42 : 0.26) }
                        GradientStop { position: 0.55; color: Theme.panel }
                        GradientStop { position: 1.0; color: Theme.panelDeep }
                    }
                }
                // plano diagonal de acento
                Rectangle {
                    visible: Theme.effects
                    x: parent.width - 116; y: -40
                    width: 74; height: parent.height + 60
                    rotation: 22
                    color: Theme.alpha(cell.accent, cell.hovered ? 0.16 : 0.08)
                }
                Rectangle {
                    anchors.left: parent.left; anchors.top: parent.top
                    width: 26; height: 2
                    color: cell.hovered ? Theme.highlight : Theme.accent
                }
                Rectangle {
                    anchors.left: parent.left; anchors.top: parent.top
                    width: 2; height: 16
                    color: Theme.accent
                    opacity: 0.5
                }
                Rectangle {
                    anchors.fill: parent
                    color: "transparent"
                    border.color: cell.hovered ? Theme.alpha(cell.accent, 0.85) : Theme.alpha(Theme.text, 0.08)
                    border.width: 1
                    Behavior on border.color {
                        enabled: Theme.motion
                        ColorAnimation { duration: Theme.durFast }
                    }
                }

                // retrato grande
                DLAnimatedImage {
                    id: art
                    x: 10
                    y: 14
                    width: parent.width - 20
                    height: 170
                    source: cell.art
                    visible: cell.art !== ""
                    sourceSizeW: Math.round(width * 1.6)
                    sourceSizeH: Math.round(height * 1.6)
                    fillMode: Image.PreserveAspectFit
                    hAlign: Image.AlignHCenter
                    vAlign: Image.AlignBottom
                    hovered: cell.hovered
                    zoomOnHover: true
                    hoverScale: 1.06
                }
                Text {
                    visible: !art.ready
                    anchors.horizontalCenter: parent.horizontalCenter
                    y: 48
                    text: String(cell.name || "?").substring(0, 2).toUpperCase()
                    color: Theme.mix(cell.accent, Theme.text, 0.4)
                    font.family: Theme.fDisplay
                    font.pixelSize: 54
                }
                // fundido inferior del retrato
                Rectangle {
                    x: 1; y: 132
                    width: parent.width - 2; height: 54
                    gradient: Gradient {
                        GradientStop { position: 0.0; color: Theme.alpha(Theme.panel, 0.0) }
                        GradientStop { position: 1.0; color: Theme.alpha(Theme.panel, 0.98) }
                    }
                }

                // nombre
                Text {
                    x: 12; y: 186
                    width: parent.width - 24
                    horizontalAlignment: Text.AlignHCenter
                    text: cell.name.toUpperCase()
                    color: Theme.text
                    font.family: Theme.fDisplay
                    font.pixelSize: 21
                    font.letterSpacing: 1.6
                    elide: Text.ElideRight
                }
                Text {
                    x: 12; y: 214
                    width: parent.width - 24
                    horizontalAlignment: Text.AlignHCenter
                    text: cell.games + (cell.games === 1 ? qsTr(" partida") : qsTr(" partidas"))
                        + (cell.masteryText ? ("  ·  " + cell.masteryText) : "")
                    color: Theme.textDim
                    font.family: Theme.fBody
                    font.pixelSize: 13
                    font.letterSpacing: 0.6
                }

                // winrate + KDA
                Item {
                    x: 12; y: 240
                    width: parent.width - 24
                    height: 46
                    Rectangle {
                        anchors.centerIn: parent
                        width: 1; height: 36
                        color: Theme.alpha(Theme.text, 0.14)
                    }
                    Text {
                        width: parent.width / 2
                        anchors.verticalCenter: parent.verticalCenter
                        anchors.verticalCenterOffset: -2
                        horizontalAlignment: Text.AlignHCenter
                        text: cell.winRateText
                        color: cell.winRate >= 0.5 ? Theme.winLight : (cell.winRate < 0 ? Theme.textDim : Theme.lossLight)
                        font.family: Theme.fNum
                        font.weight: Font.Bold
                        font.pixelSize: 33
                    }
                    Column {
                        x: parent.width / 2
                        width: parent.width / 2
                        anchors.verticalCenter: parent.verticalCenter
                        spacing: -2
                        Text {
                            width: parent.width
                            horizontalAlignment: Text.AlignHCenter
                            text: cell.kdaText
                            color: Theme.text
                            font.family: Theme.fNum
                            font.weight: Font.Bold
                            font.pixelSize: 27
                        }
                        Text {
                            width: parent.width
                            horizontalAlignment: Text.AlignHCenter
                            text: qsTr("KDA")
                            color: Theme.textMute
                            font.family: Theme.fBody
                            font.weight: Font.DemiBold
                            font.pixelSize: 13
                            font.letterSpacing: 1.8
                        }
                    }
                }

                // barra de winrate
                Item {
                    id: rateBar
                    x: 12; y: 296
                    width: parent.width - 24
                    height: 8
                    property bool entered: false
                    Component.onCompleted: Qt.callLater(function() { rateBar.entered = true })
                    Rectangle { x: 0; y: 3; width: parent.width; height: 2; color: Theme.alpha(Theme.bg0, 0.9) }
                    Rectangle {
                        x: 0; y: 3
                        width: parent.width * (rateBar.entered ? 1 : 0) * Math.max(0, Math.min(1, cell.winRate < 0 ? 0 : cell.winRate))
                        height: 2
                        color: cell.winRate >= 0.5 ? Theme.win : Theme.loss
                        Behavior on width {
                            enabled: Theme.motion
                            NumberAnimation { duration: Theme.durReveal; easing.type: Easing.OutCubic }
                        }
                    }
                    Rectangle {
                        x: parent.width / 2 - 1; y: 1
                        width: 2; height: 6
                        color: Theme.alpha(Theme.text, 0.55)
                    }
                }

                Text {
                    x: 12; y: 312
                    width: parent.width - 24
                    horizontalAlignment: Text.AlignHCenter
                    text: cell.kText + " / " + cell.dText + " / " + cell.aText + "  ·  " + cell.soulsText + " spm"
                    color: Theme.textDim
                    font.family: Theme.fNum
                    font.pixelSize: 14
                    font.letterSpacing: 0.3
                    fontSizeMode: Text.HorizontalFit
                    minimumPixelSize: 10
                    elide: Text.ElideRight
                }
                Rectangle {
                    x: 12; y: 332
                    width: parent.width - 24
                    height: 4
                    radius: 2
                    color: Theme.alpha(Theme.bg0, 0.9)
                    Rectangle {
                        width: parent.width * Math.max(0, Math.min(1, cell.masteryProgress || 0))
                        height: parent.height
                        radius: 2
                        color: cell.accent
                    }
                }
                DLIcon {
                    x: parent.width - 22; y: 300
                    name: "medal"
                    size: 13
                    tint: cell.accent
                    opacity: 0.85
                }

                MouseArea {
                    id: cellMouse
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onEntered: Audio.play("hero_select")
                    onClicked: {
                        Audio.play("hero_select_play")
                        Heroes.openHero(cell.heroId)
                    }
                }
                }
            }
        }
    }

    // sin resultados con el filtro actual
    Column {
        visible: screen.ready && screen.shown === 0 && !Heroes.detailOpen && !screen.galleryOpen
        anchors.centerIn: parent
        spacing: 8
        DLIcon { name: "search"; size: 26; tint: Theme.textDim; anchors.horizontalCenter: parent.horizontalCenter }
        Text {
            anchors.horizontalCenter: parent.horizontalCenter
            text: qsTr("Ningún héroe coincide con el filtro.")
            color: Theme.textDim
            font.family: Theme.fBody
            font.pixelSize: Theme.fsBody
        }
    }

    // ------------------------------------------------------------- galeria de heroes e items
    Item {
        id: galleryView
        visible: screen.galleryOpen && !Heroes.detailOpen
        anchors.top: header.bottom
        anchors.topMargin: 8
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        anchors.leftMargin: Theme.pagePad
        anchors.rightMargin: Theme.pagePad
        anchors.bottomMargin: 12

        Item {
            id: galleryBar
            width: parent.width
            height: 38

            Row {
                anchors.left: parent.left
                anchors.verticalCenter: parent.verticalCenter
                spacing: 10
                DLButton {
                    compact: true
                    kind: Gallery.tab === 0 ? "primary" : "ghost"
                    icon: "heroes"
                    text: qsTr("Héroes") + " · " + Gallery.heroTotal
                    onClicked: Gallery.setTab(0)
                }
                DLButton {
                    compact: true
                    kind: Gallery.tab === 1 ? "primary" : "ghost"
                    icon: "diamond"
                    text: qsTr("Ítems") + " · " + Gallery.itemTotal
                    onClicked: Gallery.setTab(1)
                }
            }
            DLTextField {
                width: 240
                height: 36
                anchors.right: parent.right
                anchors.verticalCenter: parent.verticalCenter
                icon: "search"
                placeholder: Gallery.tab === 0 ? qsTr("Buscar héroe…") : qsTr("Buscar objeto…")
                text: Gallery.searchText
                onTextEdited: (value) => Gallery.setSearchText(value)
            }
        }

        // ---- heroes oficiales: tarjeta con retrato y nombre
        GridView {
            id: heroGallery
            visible: Gallery.tab === 0
            anchors.top: galleryBar.bottom
            anchors.topMargin: 8
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.bottom: parent.bottom
            clip: true
            reuseItems: true
            cacheBuffer: 700
            boundsBehavior: Flickable.StopAtBounds
            model: Gallery.heroes
            readonly property int cols: Math.max(3, Math.floor(width / 212))
            cellWidth: width / cols
            cellHeight: 282
            ScrollBar.vertical: ScrollBar {
                policy: ScrollBar.AsNeeded
                contentItem: Rectangle { implicitWidth: 6; color: Theme.alpha(Theme.accent, 0.55) }
                background: Item { implicitWidth: 6 }
            }
            delegate: Item {
                id: heroCell
                required property string name
                required property string card
                required property string small
                required property color color
                width: heroGallery.cellWidth
                height: heroGallery.cellHeight
                readonly property bool hovered: heroMouse.containsMouse

                Item {
                    anchors.fill: parent
                    anchors.margins: 7
                    Rectangle {
                        anchors.fill: parent
                        color: Theme.panelDeep
                        border.width: 1
                        border.color: heroCell.hovered ? Theme.alpha(heroCell.color, 0.9) : Theme.alpha(Theme.text, 0.08)
                        clip: true
                        Behavior on border.color {
                            enabled: Theme.motion
                            ColorAnimation { duration: Theme.durFast }
                        }
                        // tarjeta oficial (280x380); si el heroe solo trae icono de 128 px,
                        // se muestra centrado sin ampliarlo (sin pixelado)
                        Image {
                            visible: heroCell.card !== ""
                            anchors.fill: parent
                            source: heroCell.card
                            sourceSize.width: 300
                            sourceSize.height: 400
                            fillMode: Image.PreserveAspectCrop
                            asynchronous: true
                            cache: true
                            smooth: true
                            opacity: heroCell.hovered ? 1.0 : 0.86
                            scale: heroCell.hovered ? 1.045 : 1.0
                            Behavior on opacity {
                                enabled: Theme.motion
                                NumberAnimation { duration: Theme.durBase; easing.type: Easing.OutCubic }
                            }
                            Behavior on scale {
                                enabled: Theme.motion
                                NumberAnimation { duration: Theme.durBase; easing.type: Easing.OutCubic }
                            }
                        }
                        Rectangle {
                            visible: heroCell.card === ""
                            anchors.fill: parent
                            gradient: Gradient {
                                GradientStop { position: 0.0; color: Theme.mix(Theme.panel, heroCell.color, 0.22) }
                                GradientStop { position: 1.0; color: Theme.panelDeep }
                            }
                        }
                        Image {
                            visible: heroCell.card === ""
                            anchors.centerIn: parent
                            anchors.verticalCenterOffset: -18
                            width: 108
                            height: 108
                            source: heroCell.small
                            sourceSize.width: 128
                            sourceSize.height: 128
                            fillMode: Image.PreserveAspectFit
                            asynchronous: true
                            cache: true
                            smooth: true
                            scale: heroCell.hovered ? 1.05 : 1.0
                            Behavior on scale {
                                enabled: Theme.motion
                                NumberAnimation { duration: Theme.durBase; easing.type: Easing.OutCubic }
                            }
                        }
                        Rectangle {
                            anchors.left: parent.left
                            anchors.right: parent.right
                            anchors.bottom: parent.bottom
                            height: 84
                            gradient: Gradient {
                                GradientStop { position: 0.0; color: "transparent" }
                                GradientStop { position: 1.0; color: Theme.alpha(Theme.bg0, 0.94) }
                            }
                        }
                        Rectangle {
                            anchors.left: parent.left
                            anchors.bottom: parent.bottom
                            width: parent.width * (heroCell.hovered ? 1 : 0.42)
                            height: 2
                            color: heroCell.color
                            Behavior on width {
                                enabled: Theme.motion
                                NumberAnimation { duration: Theme.durBase; easing.type: Easing.OutCubic }
                            }
                        }
                    }
                    Text {
                        anchors.left: parent.left
                        anchors.leftMargin: 10
                        anchors.right: parent.right
                        anchors.rightMargin: 10
                        anchors.bottom: parent.bottom
                        anchors.bottomMargin: 10
                        height: 26
                        text: heroCell.name.toUpperCase()
                        color: heroCell.hovered ? Theme.highlight : Theme.text
                        font.family: Theme.fDisplay
                        font.pixelSize: 17
                        font.letterSpacing: 1.2
                        elide: Text.ElideRight
                        verticalAlignment: Text.AlignBottom
                    }
                }
                MouseArea {
                    id: heroMouse
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onEntered: Audio.play("hover_card")
                    onClicked: Audio.play("click_press")
                }
            }
        }

        // ---- items oficiales: icono grande (>= 56 px) y nombre
        GridView {
            id: itemGallery
            visible: Gallery.tab === 1
            anchors.top: galleryBar.bottom
            anchors.topMargin: 8
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.bottom: parent.bottom
            clip: true
            reuseItems: true
            cacheBuffer: 700
            boundsBehavior: Flickable.StopAtBounds
            model: Gallery.items
            readonly property int cols: Math.max(4, Math.floor(width / 146))
            cellWidth: width / cols
            cellHeight: 152
            ScrollBar.vertical: ScrollBar {
                policy: ScrollBar.AsNeeded
                contentItem: Rectangle { implicitWidth: 6; color: Theme.alpha(Theme.accent, 0.55) }
                background: Item { implicitWidth: 6 }
            }
            delegate: Item {
                id: itemCell
                required property string name
                required property string icon
                width: itemGallery.cellWidth
                height: itemGallery.cellHeight
                readonly property bool hovered: itemMouse.containsMouse

                Column {
                    anchors.fill: parent
                    anchors.margins: 6
                    spacing: 6
                    Item {
                        width: 78
                        height: 78
                        anchors.horizontalCenter: parent.horizontalCenter
                        Rectangle {
                            anchors.fill: parent
                            radius: 10
                            color: Theme.panelDeep
                            border.width: 1
                            border.color: itemCell.hovered ? Theme.alpha(Theme.accent, 0.85) : Theme.alpha(Theme.text, 0.10)
                            Behavior on border.color {
                                enabled: Theme.motion
                                ColorAnimation { duration: Theme.durFast }
                            }
                        }
                        Image {
                            anchors.fill: parent
                            anchors.margins: 5
                            source: itemCell.icon
                            sourceSize.width: 128
                            sourceSize.height: 128
                            fillMode: Image.PreserveAspectFit
                            asynchronous: true
                            cache: true
                            smooth: true
                            scale: itemCell.hovered ? 1.06 : 1.0
                            Behavior on scale {
                                enabled: Theme.motion
                                NumberAnimation { duration: Theme.durBase; easing.type: Easing.OutCubic }
                            }
                        }
                    }
                    Text {
                        width: parent.width
                        height: 34
                        horizontalAlignment: Text.AlignHCenter
                        text: itemCell.name
                        color: itemCell.hovered ? Theme.highlight : Theme.text
                        font.family: Theme.fBody
                        font.pixelSize: 12
                        wrapMode: Text.WordWrap
                        maximumLineCount: 2
                        elide: Text.ElideRight
                    }
                }
                MouseArea {
                    id: itemMouse
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onEntered: Audio.play("hover_card")
                    onClicked: Audio.play("click_press")
                }
            }
        }

        // sin resultados en la galeria
        Text {
            visible: (Gallery.tab === 0 && Gallery.heroes.length === 0) || (Gallery.tab === 1 && Gallery.items.length === 0)
            anchors.centerIn: parent
            text: qsTr("Ningún resultado en la galería.")
            color: Theme.textDim
            font.family: Theme.fBody
            font.pixelSize: Theme.fsBody
        }
    }

    // ------------------------------------------------------------- ficha del heroe
    Item {
        id: heroDetail
        visible: Heroes.detailOpen
        anchors.top: header.bottom
        anchors.topMargin: 8
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        anchors.leftMargin: Theme.pagePad
        anchors.rightMargin: Theme.pagePad
        anchors.bottomMargin: 12

        readonly property var h: Heroes.detail && Heroes.detail.games !== undefined ? Heroes.detail : ({})
        readonly property bool ready: h.games !== undefined
        readonly property bool loading: Heroes.detailLoading && !ready
        readonly property var recent: h.recent || []
        onReadyChanged: if (ready) heroReveal.replay()

        Item {
            id: detailBar
            width: parent.width
            height: 34

            DLButton {
                id: backHeroBtn
                anchors.left: parent.left
                anchors.verticalCenter: parent.verticalCenter
                compact: true
                icon: "chevron-left"
                text: qsTr("Volver a héroes")
                onClicked: {
                    Audio.play("back")
                    Heroes.closeHero()
                }
            }
            DLButton {
                anchors.left: backHeroBtn.right
                anchors.leftMargin: 14
                anchors.verticalCenter: parent.verticalCenter
                compact: true
                icon: "history"
                text: qsTr("Filtrar historial con este héroe")
                enabled: heroDetail.ready && heroDetail.h.heroId !== undefined
                onClicked: {
                    if (!heroDetail.ready) return
                    var id = heroDetail.h.heroId
                    Heroes.closeHero()
                    App.openHeroHistory(id)
                }
            }
        }

        DLStateView {
            anchors.top: detailBar.bottom
            anchors.topMargin: 10
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.bottom: parent.bottom
            visible: heroDetail.loading
            state: "loading"
        }

        DLEntrance {
            id: heroReveal
            anchors.top: detailBar.bottom
            anchors.topMargin: 10
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.bottom: parent.bottom
            visible: heroDetail.ready
        DLPanel {
            anchors.fill: parent
            title: heroDetail.ready ? String(heroDetail.h.name || "") : qsTr("Héroe")
            subtitle: heroDetail.ready
                ? (heroDetail.h.games + (heroDetail.h.games === 1 ? qsTr(" partida") : qsTr(" partidas"))
                   + "  ·  " + heroDetail.h.winRateText + " " + qsTr("victorias")
                   + "  ·  " + heroDetail.h.kdaText + " KDA")
                : (Heroes.detailLoading ? qsTr("Cargando ficha…") : qsTr("Elige un héroe en la rejilla"))
            icon: "heroes"

            // ---------- columna izquierda: retrato + racha
            Item {
                id: heroLeft
                x: 0; y: 0
                width: 236
                height: parent.height

                readonly property var pose: {
                    if (!heroDetail.ready) return ""
                    var h = heroDetail.h
                    var preferred = h.winRate >= 0.5 ? h.gloat : h.critical
                    return preferred || h.gloat || h.critical || ""
                }
                HoverHandler { id: poseHover }
                // halo del acento detras de la pose
                Rectangle {
                    visible: Theme.effects && heroPose.ready
                    x: 28; y: 22
                    width: 180; height: 180
                    radius: width / 2
                    color: Theme.alpha(heroDetail.h.accent || Theme.accent, 0.12)
                    SequentialAnimation on scale {
                        running: Theme.effects && Theme.motion && heroPose.ready && heroDetail.visible
                        loops: Animation.Infinite
                        NumberAnimation { from: 0.92; to: 1.08; duration: 2200; easing.type: Easing.InOutSine }
                        NumberAnimation { from: 1.08; to: 0.92; duration: 2200; easing.type: Easing.InOutSine }
                    }
                    SequentialAnimation on opacity {
                        running: Theme.effects && Theme.motion && heroPose.ready && heroDetail.visible
                        loops: Animation.Infinite
                        NumberAnimation { from: 0.55; to: 1.0; duration: 2200; easing.type: Easing.InOutSine }
                        NumberAnimation { from: 1.0; to: 0.55; duration: 2200; easing.type: Easing.InOutSine }
                    }
                }
                DLAnimatedImage {
                    id: heroPose
                    visible: heroLeft.pose !== ""
                    x: 18
                    y: 0
                    width: 200
                    height: 232
                    source: heroLeft.pose
                    sourceSizeW: 400
                    sourceSizeH: 464
                    fillMode: Image.PreserveAspectFit
                    hAlign: Image.AlignHCenter
                    vAlign: Image.AlignBottom
                    hovered: poseHover.hovered
                    zoomOnHover: true
                    hoverScale: 1.055
                    floatMotion: true
                }
                DLHeroPlate {
                    id: heroBig
                    visible: !heroPose.ready
                    x: 10
                    y: 2
                    size: 190
                    showTick: false
                    art: heroDetail.h.art || ""
                    heroName: heroDetail.h.name || "?"
                    accent: heroDetail.h.accent || Theme.accent
                }
                Text {
                    x: 0
                    y: 240
                    width: parent.width
                    horizontalAlignment: Text.AlignHCenter
                    text: heroDetail.ready ? (heroDetail.h.wins + " " + qsTr("V") + "  ·  " + heroDetail.h.losses + " " + qsTr("D")) : ""
                    color: Theme.text
                    font.family: Theme.fNum
                    font.weight: Font.Bold
                    font.pixelSize: 22
                }
                Text {
                    x: 0
                    y: 270
                    width: parent.width
                    horizontalAlignment: Text.AlignHCenter
                    text: heroDetail.ready ? (qsTr("Racha actual: ") + heroDetail.h.streakText) : ""
                    color: Theme.textDim
                    font.family: Theme.fBody
                    font.pixelSize: 14
                    elide: Text.ElideRight
                }
            }

            // ---------- columna derecha: metricas + ultimas partidas
            Item {
                id: heroRight
                x: 260
                y: 0
                width: parent.width - x
                height: parent.height

                Row {
                    id: heroStats
                    x: 0; y: 0
                    width: parent.width
                    height: 62
                    spacing: 10
                    Repeater {
                        model: heroDetail.ready ? [
                            { label: qsTr("Winrate"), value: heroDetail.h.winRateText },
                            { label: qsTr("K / D / A"), value: heroDetail.h.avgKillsText + " / " + heroDetail.h.avgDeathsText + " / " + heroDetail.h.avgAssistsText },
                            { label: qsTr("Souls / min"), value: heroDetail.h.soulsMinText },
                            { label: qsTr("KDA"), value: heroDetail.h.kdaText },
                            { label: qsTr("Dominio"), value: heroDetail.h.masteryText || "—" }
                        ] : []
                        Item {
                            width: (heroStats.width - 40) / 5
                            height: heroStats.height
                            Text {
                                x: 0; y: 0
                                width: parent.width
                                text: modelData.label
                                color: Theme.textMute
                                font.family: Theme.fBody
                                font.weight: Font.DemiBold
                                font.pixelSize: 13
                                font.letterSpacing: 1.2
                                elide: Text.ElideRight
                            }
                            Text {
                                x: 0; y: 18
                                width: parent.width
                                text: modelData.value
                                color: Theme.highlight
                                font.family: Theme.fNum
                                font.weight: Font.Bold
                                font.pixelSize: 26
                                elide: Text.ElideRight
                            }
                            Rectangle {
                                visible: index === 4
                                x: 0; y: 52
                                width: parent.width - 10
                                height: 4
                                radius: 2
                                color: Theme.alpha(Theme.text, 0.12)
                                Rectangle {
                                    width: parent.width * Math.max(0, Math.min(1, heroDetail.h.masteryProgress || 0))
                                    height: parent.height
                                    radius: 2
                                    color: Theme.gold
                                }
                            }
                        }
                    }
                }

                Rectangle {
                    id: heroRule
                    x: 0; y: 68
                    width: parent.width
                    height: 1
                    color: Theme.alpha(Theme.brass, 0.3)
                }

                Text {
                    id: recentTitle
                    x: 0; y: 78
                    text: qsTr("Últimas partidas con este héroe").toUpperCase()
                    color: Theme.textDim
                    font.family: Theme.fBody
                    font.weight: Font.DemiBold
                    font.pixelSize: 13
                    font.letterSpacing: 1.4
                }

                Column {
                    x: 0; y: 102
                    width: parent.width
                    spacing: 0
                    Repeater {
                        model: heroDetail.ready ? heroDetail.recent.slice(0, 8) : []
                        Item {
                            id: row
                            width: parent.width
                            height: 27
                            readonly property bool hot: rowMouse.containsMouse
                            Rectangle {
                                anchors.fill: parent
                                color: row.hot ? Theme.alpha(Theme.accentDeep, 0.28) : "transparent"
                                Behavior on color {
                                    enabled: Theme.motion
                                    ColorAnimation { duration: Theme.durFast }
                                }
                            }
                            Rectangle {
                                anchors.bottom: parent.bottom
                                width: parent.width; height: 1
                                color: Theme.alpha(Theme.text, 0.06)
                            }
                            Text {
                                x: 0
                                anchors.verticalCenter: parent.verticalCenter
                                width: 28
                                text: modelData.resultText
                                color: modelData.won === 1 ? Theme.winLight : (modelData.won === 0 ? Theme.lossLight : Theme.textDim)
                                font.family: Theme.fNum
                                font.weight: Font.Bold
                                font.pixelSize: 18
                            }
                            Text {
                                x: 36
                                anchors.verticalCenter: parent.verticalCenter
                                width: 96
                                text: modelData.dateText + " " + modelData.timeText
                                color: Theme.textDim
                                font.family: Theme.fNum
                                font.pixelSize: 14
                                elide: Text.ElideRight
                            }
                            Text {
                                x: 132
                                anchors.verticalCenter: parent.verticalCenter
                                width: 92
                                text: modelData.kills + " / " + modelData.deaths + " / " + modelData.assists
                                color: Theme.text
                                font.family: Theme.fNum
                                font.pixelSize: 16
                            }
                            Text {
                                x: 230
                                anchors.verticalCenter: parent.verticalCenter
                                width: 62
                                horizontalAlignment: Text.AlignRight
                                text: modelData.kdaText
                                color: modelData.won === 1 ? Theme.winLight : (modelData.won === 0 ? Theme.lossLight : Theme.textDim)
                                font.family: Theme.fNum
                                font.weight: Font.Bold
                                font.pixelSize: 17
                            }
                            Text {
                                x: 302
                                anchors.verticalCenter: parent.verticalCenter
                                width: 78
                                horizontalAlignment: Text.AlignRight
                                text: modelData.soulsText
                                color: Theme.souls
                                font.family: Theme.fNum
                                font.pixelSize: 15
                            }
                            Text {
                                x: 390
                                anchors.verticalCenter: parent.verticalCenter
                                width: 56
                                horizontalAlignment: Text.AlignRight
                                text: modelData.durationText
                                color: Theme.textDim
                                font.family: Theme.fNum
                                font.pixelSize: 14
                            }
                            MouseArea {
                                id: rowMouse
                                anchors.fill: parent
                                hoverEnabled: true
                                cursorShape: Qt.PointingHandCursor
                                onClicked: {
                                    var id = modelData.matchId
                                    Heroes.closeHero()
                                    App.openMatch(id)
                                }
                            }
                        }
                    }
                }

                Text {
                    visible: heroDetail.ready && heroDetail.recent.length === 0
                    x: 0; y: 108
                    width: parent.width
                    text: qsTr("Sin partidas recientes con este héroe.")
                    color: Theme.textDim
                    font.family: Theme.fBody
                    font.pixelSize: Theme.fsBody
                }
            }
        }
        }
    }
}
