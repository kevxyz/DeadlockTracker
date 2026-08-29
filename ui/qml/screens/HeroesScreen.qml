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
        kicker: "Deadlock Tracker"
        title: qsTr("Héroes")
        subtitle: screen.ready
                  ? (screen.shown + " / " + screen.total + " " + qsTr("héroes") + "  ·  " + screen.total + " " + qsTr("con partidas") + "  ·  clic para ver la ficha")
                  : qsTr("Todos los héroes que has jugado")

        DLTextField {
            width: 216
            height: 38
            icon: "search"
            placeholder: qsTr("Buscar héroe…")
            text: Heroes.searchText
            onTextEdited: (value) => Heroes.setSearchText(value)
        }
        DLSelect {
            width: 160
            options: Heroes.minOptions
            currentIndex: Heroes.minIndex
            onActivated: (index) => Heroes.setMinIndex(index)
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
        visible: Heroes.state !== "ready"
        state: Heroes.state
        message: Heroes.state === "empty" ? qsTr("No hay héroes con partidas guardadas.")
            : Heroes.state === "offline" ? qsTr("No se pudo consultar la base local. Revisa tu conexión.") : Heroes.errorText
        onAction: Heroes.retry()
    }

    // ------------------------------------------------------------- rejilla de carteles
    GridView {
        id: grid
        visible: screen.ready && !Heroes.detailOpen
        anchors.top: header.bottom
        anchors.topMargin: 4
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
        cellHeight: 346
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
                    elide: Text.ElideRight
                }

                MouseArea {
                    id: cellMouse
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: Heroes.openHero(cell.heroId)
                }
                }
            }
        }
    }

    // sin resultados con el filtro actual
    Column {
        visible: screen.ready && screen.shown === 0 && !Heroes.detailOpen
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

    // ------------------------------------------------------------- ficha del heroe
    Item {
        id: heroDetail
        visible: Heroes.detailOpen
        anchors.top: header.bottom
        anchors.topMargin: 8
        anchors.left: parent.left
        anchors.right: parent.right
