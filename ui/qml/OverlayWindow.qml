import QtQuick
import QtQuick.Window
import Deadlock 1.0
import "theme"

// Overlay externo de solo lectura: ventana normal de Windows encima del juego,
// sin foco y con clics atravesados. No se inyecta en el juego, no lee su memoria
// y no envia entradas. Lee la barra superior del HUD con una captura externa y
// usa el registro (-condebug) y la API publica como respaldo.
Window {
    id: overlay
    objectName: "overlayWindow"
    visible: App.overlayVisible
    color: "transparent"
    flags: Qt.Window | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint
        | Qt.WindowDoesNotAcceptFocus | Qt.WindowTransparentForInput | Qt.Tool
    title: "Deadlock Ledger Overlay"
    width: 420
    height: card.height

    readonly property int margin: 18
    // Arriba se deja libre la banda del HUD (retratos) para no taparla.
    readonly property int topSafe: Math.max(margin, Math.round(Screen.desktopAvailableHeight * 0.13))
    readonly property string corner: App.overlayCorner
    readonly property string team: App.overlayTeam
    readonly property color teamColor: team === "sapphire" ? "#57AEFF"
                                        : team === "amber" ? "#FFB648"
                                        : Theme.accent
    readonly property color teamSoft: team === "sapphire" ? "#C4E2FF"
                                       : team === "amber" ? "#FFE2B8"
                                       : Theme.accentSoft
    readonly property var hero: App.overlayHero
    readonly property bool hasHero: hero.name !== undefined && hero.name !== ""
    readonly property var allies: App.overlayAllies
    readonly property var enemies: App.overlayEnemies
    readonly property bool preview: App.overlayPreview

    x: corner.indexOf("right") >= 0
       ? Math.max(margin, Screen.desktopAvailableWidth - width - margin)
       : margin
    y: (corner === "left-center" || corner === "right-center")
       ? Math.max(margin, Math.round((Screen.desktopAvailableHeight - height) / 2))
       : corner.indexOf("bottom") >= 0
         ? Math.max(margin, Screen.desktopAvailableHeight - height - margin)
         : topSafe

    Rectangle {
        id: card
        width: overlay.width
        height: content.implicitHeight + 32
        color: "transparent"

        // Fondo oscuro con un tinte del color del equipo.
        Rectangle {
            anchors.fill: parent
            radius: 18
            color: "#0B0D12"
            opacity: 0.95
        }
        Rectangle {
            anchors.fill: parent
            radius: 18
            gradient: Gradient {
                orientation: Gradient.Horizontal
                GradientStop { position: 0.0; color: Theme.alpha(overlay.teamColor, 0.20) }
                GradientStop { position: 0.42; color: Theme.alpha(overlay.teamColor, 0.04) }
                GradientStop { position: 1.0; color: "transparent" }
            }
        }
        Rectangle {
            anchors.fill: parent
            radius: 18
            color: "transparent"
            border.width: 1
            border.color: Theme.alpha(overlay.teamColor, 0.5)
        }
        // Barra de acento lateral.
        Rectangle {
            x: 0
            y: 24
            width: 3
            height: Math.max(0, card.height - 48)
            radius: 2
            color: overlay.teamColor
        }

        Column {
            id: content
            x: 20
            y: 16
            width: parent.width - 40
            spacing: 12

            // ------------------------------------------------------ cabecera
            Item {
                width: parent.width
                height: 22

                Text {
                    anchors.left: parent.left
                    anchors.verticalCenter: parent.verticalCenter
                    text: "DEADLOCK LEDGER"
                    color: overlay.teamSoft
                    font.family: Theme.fBody
                    font.weight: Font.Bold
                    font.pixelSize: 10
                    font.letterSpacing: 2.2
                }

                Row {
                    anchors.right: parent.right
                    anchors.verticalCenter: parent.verticalCenter
                    spacing: 6

                    Rectangle {
                        visible: App.overlayTeamName !== ""
                        height: 20
                        width: teamChipText.implicitWidth + 18
                        radius: 10
                        color: Theme.alpha(overlay.teamColor, 0.2)
                        border.color: Theme.alpha(overlay.teamColor, 0.7)
                        border.width: 1

                        Text {
                            id: teamChipText
                            anchors.centerIn: parent
                            text: App.overlayTeamName.toUpperCase()
                            color: overlay.teamSoft
                            font.family: Theme.fBody
                            font.weight: Font.Bold
                            font.pixelSize: 9
                            font.letterSpacing: 1.2
                        }
                    }

                    Rectangle {
                        height: 20
                        width: stateText.implicitWidth + 16
                        radius: 10
                        color: "transparent"
                        border.color: Theme.alpha(Theme.text, 0.22)
                        border.width: 1

                        Text {
                            id: stateText
                            anchors.centerIn: parent
                            text: overlay.preview ? qsTr("VISTA PREVIA") : qsTr("EN PARTIDA")
                            color: Theme.textDim
                            font.family: Theme.fBody
                            font.weight: Font.DemiBold
                            font.pixelSize: 9
                            font.letterSpacing: 1.2
                        }
                    }
                }
            }

            // --------------------------------------------------------- héroe
            Row {
                width: parent.width
                spacing: 14
                visible: overlay.hasHero
                height: visible ? 96 : 0

                Rectangle {
                    width: 76
                    height: 96
                    radius: 12
                    color: Theme.panelDeep
                    border.color: Theme.alpha(overlay.teamColor, 0.75)
                    border.width: 1
                    clip: true

                    Image {
                        id: heroArt
                        anchors.fill: parent
                        anchors.margins: 1
                        source: overlay.hero.art || overlay.hero.card || ""
                        fillMode: Image.PreserveAspectCrop
                        sourceSize: Qt.size(190, 240)
                        asynchronous: true
                        visible: status === Image.Ready
                    }
                    Text {
                        anchors.centerIn: parent
                        visible: heroArt.status !== Image.Ready
                        text: (overlay.hero.name || "?").charAt(0)
                        color: Theme.highlight
                        font.family: Theme.fDisplay
                        font.pixelSize: 32
                    }
                }

                Column {
                    anchors.verticalCenter: parent.verticalCenter
                    width: parent.width - 90
                    spacing: 4

                    Text {
                        text: qsTr("TU HÉROE")
                        color: overlay.teamSoft
                        font.family: Theme.fBody
                        font.weight: Font.DemiBold
                        font.pixelSize: 9
                        font.letterSpacing: 1.8
                    }
                    Text {
                        width: parent.width
                        text: overlay.hero.name || ""
                        color: Theme.highlight
                        font.family: Theme.fDisplay
                        font.pixelSize: 29
                        font.letterSpacing: 0.4
                        elide: Text.ElideRight
                    }
                    Rectangle {
                        width: 38
                        height: 2
                        radius: 1
                        color: overlay.teamColor
                    }
                }
            }

            Text {
                width: parent.width
                visible: !overlay.hasHero
                wrapMode: Text.WordWrap
                text: App.overlayStatus
                color: Theme.textDim
                font.family: Theme.fBody
                font.pixelSize: 13
            }

            // ----------------------------------------------------- tu equipo
            Column {
                width: parent.width
                spacing: 6
                visible: overlay.allies.length > 0

                Text {
                    text: qsTr("TU EQUIPO")
                    color: overlay.teamSoft
                    font.family: Theme.fBody
                    font.weight: Font.DemiBold
                    font.pixelSize: 9
                    font.letterSpacing: 1.8
                }

                Flow {
                    width: parent.width
                    spacing: 6

                    Repeater {
                        model: overlay.allies

                        Rectangle {
                            height: 30
                            width: mateRow.implicitWidth + 12
                            radius: 15
                            color: Theme.alpha(Theme.text, 0.06)
                            border.color: Theme.alpha(overlay.teamColor, 0.35)
                            border.width: 1

                            Row {
                                id: mateRow
                                anchors.centerIn: parent
                                spacing: 6

                                Rectangle {
                                    width: 22
                                    height: 22
                                    radius: 11
                                    color: Theme.panelDeep
                                    border.color: Theme.alpha(overlay.teamColor, 0.5)
                                    border.width: 1
                                    clip: true

                                    Image {
                                        id: mateImage
                                        anchors.fill: parent
                                        source: modelData.minimap || modelData.icon || ""
                                        fillMode: Image.PreserveAspectCrop
                                        sourceSize: Qt.size(48, 48)
                                        asynchronous: true
                                        visible: status === Image.Ready
                                    }
                                    Text {
                                        anchors.centerIn: parent
                                        visible: mateImage.status !== Image.Ready
                                        text: (modelData.name || "?").charAt(0)
                                        color: Theme.highlight
                                        font.family: Theme.fDisplay
                                        font.pixelSize: 11
                                    }
                                }
                                Text {
                                    anchors.verticalCenter: parent.verticalCenter
                                    text: modelData.name || ""
                                    color: Theme.text
                                    font.family: Theme.fBody
                                    font.weight: Font.DemiBold
                                    font.pixelSize: 12
                                }
                            }
                        }
                    }
                }
            }

            // ------------------------------------------------- equipo enemigo
            Column {
                width: parent.width
                spacing: 6
                visible: overlay.enemies.length > 0

                Row {
                    spacing: 6

                    Text {
                        text: qsTr("EQUIPO ENEMIGO")
                        color: Theme.gold
                        font.family: Theme.fBody
                        font.weight: Font.DemiBold
                        font.pixelSize: 9
                        font.letterSpacing: 1.8
                    }
                    Text {
                        text: overlay.enemies.length > 0 ? "· " + overlay.enemies.length : ""
                        color: Theme.textMute
                        font.family: Theme.fNum
                        font.pixelSize: 10
                    }
                }

                Flow {
                    width: parent.width
                    spacing: 6

                    Repeater {
                        model: overlay.enemies

                        Rectangle {
                            height: 32
                            width: enemyRow.implicitWidth + 12
                            radius: 10
                            color: Theme.alpha(Theme.gold, 0.07)
                            border.color: Theme.alpha(
                                modelData.accent && modelData.accent !== "" ? modelData.accent : Theme.gold, 0.5
                            )
                            border.width: 1

                            Row {
                                id: enemyRow
                                anchors.centerIn: parent
                                spacing: 6

                                Rectangle {
                                    width: 24
                                    height: 24
                                    radius: 12
                                    color: Theme.panelDeep
                                    border.color: Theme.alpha(Theme.gold, 0.55)
                                    border.width: 1
                                    clip: true

                                    Image {
                                        id: enemyImage
                                        anchors.fill: parent
                                        source: modelData.minimap || modelData.icon || ""
                                        fillMode: Image.PreserveAspectCrop
                                        sourceSize: Qt.size(52, 52)
                                        asynchronous: true
                                        visible: status === Image.Ready
                                    }
                                    Text {
                                        anchors.centerIn: parent
                                        visible: enemyImage.status !== Image.Ready
                                        text: (modelData.name || "?").charAt(0)
                                        color: Theme.highlight
                                        font.family: Theme.fDisplay
                                        font.pixelSize: 12
                                    }
                                }
                                Text {
                                    anchors.verticalCenter: parent.verticalCenter
                                    text: modelData.name || ""
                                    color: Theme.text
                                    font.family: Theme.fBody
                                    font.weight: Font.DemiBold
                                    font.pixelSize: 12
                                }
                            }
                        }
                    }
                }
            }

            // -------------------------------------------------- build y contras
            Text {
                width: parent.width
                visible: App.overlayCore.length === 0 && !overlay.hasHero
                wrapMode: Text.WordWrap
                text: App.overlayStatus
                color: Theme.textDim
                font.family: Theme.fBody
                font.pixelSize: 13
            }

            Rectangle {
                width: parent.width
                visible: App.overlayCore.length > 0
                height: visible ? coreColumn.implicitHeight + 22 : 0
                radius: 12
                color: Theme.alpha(Theme.text, 0.045)
                border.color: Theme.alpha(Theme.text, 0.08)
                border.width: 1

                Column {
                    id: coreColumn
                    x: 12
                    y: 11
                    width: parent.width - 24
                    spacing: 3

                    Text {
                        text: qsTr("BUILD RECOMENDADA")
                        color: overlay.teamSoft
                        font.family: Theme.fBody
                        font.weight: Font.DemiBold
                        font.pixelSize: 9
                        font.letterSpacing: 1.8
                        bottomPadding: 2
                    }

                    Repeater {
                        model: App.overlayCore

                        Item {
                            width: coreColumn.width
                            height: 32

                            Rectangle {
                                width: 28
                                height: 28
                                radius: 7
                                anchors.verticalCenter: parent.verticalCenter
                                color: Theme.panelDeep
                                border.color: Theme.alpha(Theme.brass, 0.5)
                                border.width: 1
                                clip: true

                                Image {
                                    id: coreImage
                                    anchors.fill: parent
                                    anchors.margins: 2
                                    source: modelData.icon || ""
                                    fillMode: Image.PreserveAspectFit
                                    sourceSize: Qt.size(48, 48)
                                    asynchronous: true
                                    visible: status === Image.Ready
                                }
                                Text {
                                    anchors.centerIn: parent
                                    visible: coreImage.status !== Image.Ready
                                    text: (modelData.name || "?").charAt(0)
                                    color: Theme.gold
                                    font.family: Theme.fDisplay
                                    font.pixelSize: 14
                                }
                            }

                            Text {
                                x: 38
                                width: parent.width - 38 - 96
                                anchors.verticalCenter: parent.verticalCenter
                                text: modelData.name || ""
                                color: Theme.text
                                font.family: Theme.fBody
                                font.weight: Font.DemiBold
                                font.pixelSize: 13
                                elide: Text.ElideRight
                            }

                            Column {
                                anchors.right: parent.right
                                anchors.verticalCenter: parent.verticalCenter
                                width: 88
                                spacing: 0

                                Text {
                                    anchors.right: parent.right
                                    text: modelData.costText || ""
                                    color: Theme.gold
                                    font.family: Theme.fNum
                                    font.weight: Font.DemiBold
                                    font.pixelSize: 12
                                }
                                Text {
                                    anchors.right: parent.right
                                    text: modelData.winRateText || ""
                                    color: Theme.textDim
                                    font.family: Theme.fNum
                                    font.pixelSize: 10
                                }
                            }
                        }
                    }
                }
            }

            Rectangle {
                width: parent.width
                visible: App.overlayCounters.length > 0
                height: visible ? counterColumn.implicitHeight + 22 : 0
                radius: 12
                color: Theme.alpha(Theme.gold, 0.05)
                border.color: Theme.alpha(Theme.gold, 0.16)
                border.width: 1

                Column {
                    id: counterColumn
                    x: 12
                    y: 11
                    width: parent.width - 24
                    spacing: 3

                    Text {
                        text: qsTr("CONTRA EL EQUIPO ENEMIGO")
                        color: Theme.gold
                        font.family: Theme.fBody
                        font.weight: Font.DemiBold
                        font.pixelSize: 9
                        font.letterSpacing: 1.8
                        bottomPadding: 2
                    }

                    Repeater {
                        model: App.overlayCounters

                        Item {
                            width: counterColumn.width
                            height: 32

                            Rectangle {
                                width: 28
                                height: 28
                                radius: 7
                                anchors.verticalCenter: parent.verticalCenter
                                color: Theme.panelDeep
                                border.color: Theme.alpha(Theme.accent, 0.5)
                                border.width: 1
                                clip: true

                                Image {
                                    id: counterImage
                                    anchors.fill: parent
                                    anchors.margins: 2
                                    source: modelData.icon || ""
                                    fillMode: Image.PreserveAspectFit
                                    sourceSize: Qt.size(48, 48)
                                    asynchronous: true
                                    visible: status === Image.Ready
                                }
                                Text {
                                    anchors.centerIn: parent
                                    visible: counterImage.status !== Image.Ready
                                    text: (modelData.name || "?").charAt(0)
                                    color: Theme.accent
                                    font.family: Theme.fDisplay
                                    font.pixelSize: 14
                                }
                            }

                            Column {
                                x: 38
                                width: parent.width - 38 - 52
                                anchors.verticalCenter: parent.verticalCenter
                                spacing: 0

                                Text {
                                    width: parent.width
                                    text: modelData.name || ""
                                    color: Theme.text
                                    font.family: Theme.fBody
                                    font.weight: Font.DemiBold
                                    font.pixelSize: 13
                                    elide: Text.ElideRight
                                }
                                Text {
                                    width: parent.width
                                    text: (modelData.winRateText || "") + " · " + qsTr("base ") + (modelData.generalWinRateText || "")
                                    color: Theme.textDim
                                    font.family: Theme.fNum
                                    font.pixelSize: 9
                                    elide: Text.ElideRight
                                }
                            }

                            Rectangle {
                                anchors.right: parent.right
                                anchors.verticalCenter: parent.verticalCenter
                                height: 20
                                width: gainText.implicitWidth + 12
                                radius: 10
                                color: Theme.alpha(overlay.teamColor, 0.16)
                                border.color: Theme.alpha(overlay.teamColor, 0.5)
                                border.width: 1

                                Text {
                                    id: gainText
                                    anchors.centerIn: parent
                                    text: modelData.gainText || ""
                                    color: overlay.teamSoft
                                    font.family: Theme.fNum
                                    font.weight: Font.DemiBold
                                    font.pixelSize: 10
                                }
                            }
                        }
                    }
                }
            }

            // --------------------------------------------------------- pie
            Rectangle {
                width: parent.width
                height: 1
                color: Theme.alpha(Theme.text, 0.08)
            }

            Item {
                width: parent.width
                height: Math.max(noteText.implicitHeight, 22)

                Text {
                    id: noteText
                    width: parent.width - 70
                    anchors.left: parent.left
                    anchors.verticalCenter: parent.verticalCenter
                    wrapMode: Text.WordWrap
                    text: App.overlayNote
                    color: Theme.textMute
                    font.family: Theme.fBody
                    font.pixelSize: 10
                    lineHeight: 1.15
                }

                Row {
                    anchors.right: parent.right
                    anchors.verticalCenter: parent.verticalCenter
                    spacing: 5

                    Rectangle {
                        width: 26
                        height: 20
                        radius: 5
                        color: "transparent"
                        border.color: Theme.alpha(Theme.text, 0.3)
                        border.width: 1

                        Text {
                            anchors.centerIn: parent
                            text: "F8"
                            color: Theme.textDim
                            font.family: Theme.fNum
                            font.weight: Font.DemiBold
                            font.pixelSize: 10
                        }
                    }
                    Text {
                        anchors.verticalCenter: parent.verticalCenter
                        text: qsTr("ocultar")
                        color: Theme.textMute
                        font.family: Theme.fBody
                        font.pixelSize: 10
                    }
                }
            }
        }
    }
}
