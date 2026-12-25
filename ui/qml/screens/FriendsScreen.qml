import QtQuick
import Deadlock 1.0
import "../theme"
import "../components"

// Pantalla 5: Amigos. Sigue a otros jugadores y compara partidas compartidas.
Item {
    id: screen
    property int screenIndex: 4
    Component.onCompleted: Friends.enter()

    readonly property var compare: Friends.compareData || ({})

    // ------------------------------------------------------------- cabecera
    DLPageHeader {
        id: header
        x: Theme.pagePad
        y: 16
        width: parent.width - Theme.pagePad * 2
        height: 92
        index: "05"
        kicker: "Deadlock Ledger"
        title: qsTr("Amigos")
        subtitle: qsTr("Sigue a otros jugadores y compara vuestras partidas compartidas")
    }

    // ------------------------------------------------------------- anadir amigo
    Row {
        id: addRow
        x: Theme.pagePad
        y: header.y + header.height + 4
        width: parent.width - Theme.pagePad * 2
        spacing: 10

        DLTextField {
            id: friendField
            width: Math.min(420, parent.width - addBtn.width - 10)
            height: Theme.controlH
            icon: "search"
            placeholder: qsTr("ID, SteamID64, [U:1:N] o URL de Steam del amigo")
            onAccepted: {
                Friends.addFriend(friendField.text)
                friendField.text = ""
            }
        }
        DLButton {
            id: addBtn
            height: Theme.controlH
            kind: "primary"
            compact: true
            icon: "plus"
            text: qsTr("Añadir amigo")
            onClicked: {
                Friends.addFriend(friendField.text)
                friendField.text = ""
            }
        }
    }

    // ------------------------------------------------------------- estados
    DLStateView {
        anchors.top: addRow.bottom
        anchors.topMargin: 16
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        anchors.leftMargin: Theme.pagePad
        anchors.rightMargin: Theme.pagePad
        anchors.bottomMargin: 14
        visible: Friends.state !== "ready"
        state: Friends.state === "idle" ? "loading" : Friends.state
        message: Friends.state === "empty" ? qsTr("Todavía no sigues a nadie. Añade un amigo por su ID o URL de Steam.")
            : Friends.state === "offline" ? qsTr("No se pudo leer la base local.")
            : Friends.errorText
        showButton: Friends.state === "error" || Friends.state === "offline"
        onAction: Friends.reload()
    }

    // ------------------------------------------------------------- contenido
    Flickable {
        visible: Friends.state === "ready"
        anchors.top: addRow.bottom
        anchors.topMargin: 14
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        anchors.leftMargin: Theme.pagePad
        anchors.rightMargin: Theme.pagePad
        anchors.bottomMargin: 12
        clip: true
        contentWidth: width
        contentHeight: col.height + 8
        boundsBehavior: Flickable.StopAtBounds

        Column {
            id: col
            width: parent.width
            spacing: 14

            // comparativa detallada
            DLPanel {
                visible: Friends.selectedId > 0
                width: parent.width
                height: Math.max(240, compareCol.implicitHeight + 100)
                title: qsTr("Comparativa") + (screen.compare.name ? " · " + screen.compare.name : "")
                subtitle: qsTr("solo partidas donde aparecéis los dos")
                icon: "users"

                Column {
                    id: compareCol
                    width: parent.width
                    spacing: 12

                    Text {
                        visible: !screen.compare.hasData
                        width: parent.width
                        wrapMode: Text.WordWrap
                        text: qsTr("Aún no hay partidas compartidas guardadas con este amigo. Abre partidas donde aparezca para cargar la plantilla.")
                        color: Theme.textDim
                        font.family: Theme.fBody
                        font.pixelSize: 14
                    }

                    // cabecera con avatares
                    Item {
                        visible: screen.compare.hasData === true
                        width: parent.width
                        height: 112
                        Row {
                            anchors.centerIn: parent
                            spacing: 24
                        Rectangle {
                            width: 96; height: 96; radius: 48
                            color: Theme.panelDeep
                            clip: true
                            border.color: Theme.alpha(Theme.accent, 0.6)
                            border.width: 2
                            Image {
                                id: myAvatarImg
                                anchors.fill: parent
                                source: screen.compare.myAvatar ? screen.compare.myAvatar : ""
                                fillMode: Image.PreserveAspectCrop
                                visible: status === Image.Ready
                            }
                            Text {
                                anchors.centerIn: parent
                                visible: myAvatarImg.status !== Image.Ready
                                text: (screen.compare.myName || "T").charAt(0).toUpperCase()
                                color: Theme.accent
                                font.family: Theme.fDisplay
                                font.pixelSize: 28
                            }
                        }
                        Column {
                            spacing: 2
                            Text { text: screen.compare.myName || qsTr("Tú"); color: Theme.accent; font.family: Theme.fDisplay; font.pixelSize: 22; font.weight: Font.Bold }
                            Text { text: qsTr("Tú"); color: Theme.textMute; font.family: Theme.fBody; font.pixelSize: 12; font.letterSpacing: 1.5 }
                        }
                        Item { width: 24; height: 1 }
                        Rectangle {
                            width: 96; height: 96; radius: 48
                            color: Theme.panelDeep
                            clip: true
                            border.color: Theme.alpha(Theme.gold, 0.6)
                            border.width: 2
                            Image {
                                id: friendAvatarImg
                                anchors.fill: parent
                                source: screen.compare.friendAvatar ? screen.compare.friendAvatar : ""
                                fillMode: Image.PreserveAspectCrop
                                visible: status === Image.Ready
                            }
                            Text {
                                anchors.centerIn: parent
                                visible: friendAvatarImg.status !== Image.Ready
                                text: (screen.compare.name || "A").charAt(0).toUpperCase()
                                color: Theme.gold
                                font.family: Theme.fDisplay
                                font.pixelSize: 28
                            }
                        }
                        Column {
                            spacing: 2
                            Text { text: screen.compare.name || qsTr("Amigo"); color: Theme.gold; font.family: Theme.fDisplay; font.pixelSize: 22; font.weight: Font.Bold }
                            Text { text: qsTr("Amigo"); color: Theme.textMute; font.family: Theme.fBody; font.pixelSize: 12; font.letterSpacing: 1.5 }
                        }
                    }
                        }

                    // tarjetas grandes de estadisticas
                    Row {
                        visible: screen.compare.hasData === true
                        width: parent.width
                        spacing: 12
                        Rectangle {
                            width: (parent.width - 12) / 2
                            height: 150
                            radius: Theme.radiusLg
                            color: Theme.alpha(Theme.accentDeep, 0.25)
                            border.color: Theme.alpha(Theme.accent, 0.4)
                            border.width: 1
                            Column {
                                anchors.centerIn: parent
                                spacing: 6
                                Row { spacing: 6; DLIcon { name: "shield"; size: 12; tint: Theme.textMute } Text { text: qsTr("Victorias"); color: Theme.textMute; font.family: Theme.fBody; font.pixelSize: 12; font.letterSpacing: 1.5 } }
                                Text { text: (screen.compare.myWins || 0) + "/" + (screen.compare.shared || 0); color: Theme.accent; font.family: Theme.fDisplay; font.pixelSize: 34; font.weight: Font.Bold }
                                Row { spacing: 6; DLIcon { name: "diamond"; size: 12; tint: Theme.text } Text { text: qsTr("Win rate ") + ((screen.compare.myWinRate || 0) * 100).toFixed(0) + "%"; color: Theme.text; font.family: Theme.fBody; font.pixelSize: 15 } }
                                Text { text: "KDA " + (screen.compare.myKdaText || "—"); color: Theme.textDim; font.family: Theme.fBody; font.pixelSize: 15 }
                                Row { spacing: 6; DLIcon { name: "soul"; size: 12; tint: Theme.textDim } Text { text: qsTr("Souls medios ") + ((screen.compare.myAvgSouls || 0)); color: Theme.textDim; font.family: Theme.fBody; font.pixelSize: 14 } }
                            }
                        }
                        Rectangle {
                            width: (parent.width - 12) / 2
                            height: 150
                            radius: Theme.radiusLg
                            color: Theme.alpha(Theme.gold, 0.12)
                            border.color: Theme.alpha(Theme.gold, 0.4)
                            border.width: 1
                            Column {
                                anchors.centerIn: parent
                                spacing: 6
                                Row { spacing: 6; DLIcon { name: "shield"; size: 12; tint: Theme.textMute } Text { text: qsTr("Victorias"); color: Theme.textMute; font.family: Theme.fBody; font.pixelSize: 12; font.letterSpacing: 1.5 } }
                                Text { text: (screen.compare.friendWins || 0) + "/" + (screen.compare.shared || 0); color: Theme.gold; font.family: Theme.fDisplay; font.pixelSize: 34; font.weight: Font.Bold }
                                Text { text: qsTr("Win rate ") + ((screen.compare.friendWinRate || 0) * 100).toFixed(0) + "%"; color: Theme.text; font.family: Theme.fBody; font.pixelSize: 15 }
                                Text { text: "KDA " + (screen.compare.friendKdaText || "—"); color: Theme.textDim; font.family: Theme.fBody; font.pixelSize: 15 }
                                Text { text: qsTr("Souls medios ") + ((screen.compare.friendAvgSouls || 0)); color: Theme.textDim; font.family: Theme.fBody; font.pixelSize: 14 }
                            }
                        }
                    }

                    Text {
                        visible: (screen.compare.shared || 0) > 0
                        width: parent.width
                        wrapMode: Text.WordWrap
                        text: qsTr("Última partida compartida: ") + (screen.compare.lastSharedText || "—")
                        color: Theme.textDim
                        font.family: Theme.fBody
                        font.pixelSize: 13
                    }

                    Row {
                        visible: (screen.compare.shared || 0) > 0
                        spacing: 24
                        Text { text: qsTr("Juntos: ") + ((screen.compare.headToHead || {}).togetherWins || 0) + "/" + ((screen.compare.headToHead || {}).togetherGames || 0); color: Theme.accent; font.family: Theme.fBody; font.pixelSize: 14; font.weight: Font.Bold }
                        Text { text: qsTr("Rivales: ") + ((screen.compare.headToHead || {}).rivalWins || 0) + "/" + ((screen.compare.headToHead || {}).rivalGames || 0); color: Theme.gold; font.family: Theme.fBody; font.pixelSize: 14; font.weight: Font.Bold }
                        Text { text: qsTr("Muertes medias ") + ((screen.compare.myAvgDeaths || 0)) + " / " + ((screen.compare.friendAvgDeaths || 0)); color: Theme.textMute; font.family: Theme.fBody; font.pixelSize: 13 }
                    }

                    Column {
                        visible: (screen.compare.recentShared || []).length > 0
                        width: parent.width
                        spacing: 6
                        Text { text: qsTr("Últimas partidas compartidas"); color: Theme.textMute; font.family: Theme.fBody; font.pixelSize: 12; font.letterSpacing: 1 }
                        Repeater {
                            model: screen.compare.recentShared || []
                            Rectangle {
                                width: compareCol.width
                                height: 30
                                radius: 6
                                color: Theme.alpha(Theme.panel, 0.6)
                                Row {
                                    anchors.verticalCenter: parent.verticalCenter
                                    anchors.left: parent.left
                                    anchors.leftMargin: 10
                                    spacing: 12
                                    Text { text: modelData.dateText; color: Theme.textDim; font.family: Theme.fBody; font.pixelSize: 12; width: 130 }
                                    Text { text: qsTr("Tú ") + modelData.resultText + "  " + modelData.myKdaText; color: Theme.text; font.family: Theme.fBody; font.pixelSize: 12; width: 120 }
                                    Text { text: qsTr("Amigo ") + modelData.friendResultText + "  " + modelData.friendKdaText; color: Theme.textDim; font.family: Theme.fBody; font.pixelSize: 12; width: 130 }
                                    Text { text: modelData.sameTeam ? qsTr("mismo equipo") : qsTr("rivales"); color: Theme.textMute; font.family: Theme.fBody; font.pixelSize: 12 }
                                }
                            }
                        }
                    }
                }
            }

            // lista de amigos
            Repeater {
                model: Friends.friends
                Rectangle {
                    width: col.width
                    height: 82
                    radius: 12
                    color: Theme.alpha(Theme.panel, 0.85)
                    border.color: Theme.alpha(Theme.brass, 0.35)
                    border.width: 1

                    Row {
                        anchors.fill: parent
                        anchors.leftMargin: 18
                        anchors.rightMargin: 14
                        spacing: 14

                        Column {
                            anchors.verticalCenter: parent.verticalCenter
                            width: parent.width - favBtn.width - openBtn.width - removeBtn.width - 60
                            spacing: 3
                            Text {
                                text: App.maskName(modelData.name)
                                color: Theme.highlight
                                font.family: Theme.fDisplay
                                font.pixelSize: 20
                                elide: Text.ElideRight
                                width: parent.width
                            }
                            Text {
                                text: modelData.shared > 0
                                    ? qsTr("Partidas compartidas: ") + modelData.shared + "  ·  " + qsTr("Tú ") + modelData.myWinRateText + "  ·  " + qsTr("Amigo ") + modelData.friendWinRateText
                                    : qsTr("Sin partidas compartidas guardadas todavía")
                                color: Theme.textDim
                                font.family: Theme.fBody
                                font.pixelSize: 13
                                elide: Text.ElideRight
                                width: parent.width
                            }
                        }
                        DLButton {
                            id: favBtn
                            anchors.verticalCenter: parent.verticalCenter
                            compact: true
                            icon: "users"
                            text: qsTr("Comparar")
                            onClicked: Friends.selectFriend(modelData.id)
                        }
                        DLButton {
                            id: openBtn
                            anchors.verticalCenter: parent.verticalCenter
                            compact: true
                            icon: "heroes"
                            text: qsTr("Ver perfil")
                            onClicked: Friends.openFriend(modelData.id)
                        }
                        DLButton {
                            id: removeBtn
                            anchors.verticalCenter: parent.verticalCenter
                            compact: true
                            icon: "trash"
                            text: qsTr("Quitar")
                            onClicked: Friends.removeFriend(modelData.id)
                        }
                    }
                }
            }

            // estadisticas de equipo (party)
            Column {
                visible: (Friends.partyData || []).length > 0
                width: col.width
                spacing: 8
                Text {
                    text: qsTr("Equipo (party)")
                    color: Theme.textMute
                    font.family: Theme.fBody
                    font.pixelSize: 12
                    font.letterSpacing: 1.5
                }
                Repeater {
                    model: Friends.partyData || []
                    Rectangle {
                        width: col.width
                        height: 56
                        radius: 10
                        color: Theme.alpha(Theme.panel, 0.85)
                        border.color: Theme.alpha(Theme.brass, 0.25)
                        border.width: 1
                        Row {
                            anchors.fill: parent
                            anchors.leftMargin: 16
                            anchors.rightMargin: 16
                            spacing: 14
                            Column {
                                anchors.verticalCenter: parent.verticalCenter
                                width: parent.width - 284
                                spacing: 2
                                Text {
                                    text: App.maskName(modelData.name)
                                    color: Theme.highlight
                                    font.family: Theme.fDisplay
                                    font.pixelSize: 20
                                    elide: Text.ElideRight
                                    width: parent.width
                                }
                                Text {
                                    text: qsTr("Juntos: ") + modelData.games + "  ·  " + qsTr("Win rate ") + (modelData.winRate * 100).toFixed(0) + "%"
                                    color: Theme.textDim
                                    font.family: Theme.fBody
                                    font.pixelSize: 14
                                    width: parent.width
                                }
                            }
                            Text {
                                anchors.verticalCenter: parent.verticalCenter
                                text: (modelData.synergy >= 0 ? "+" : "") + modelData.synergy + qsTr(" pts sinergia")
                                color: modelData.synergy >= 0 ? Theme.accent : Theme.gold
                                font.family: Theme.fBody
                                font.pixelSize: 14
                                font.weight: Font.Bold
                                width: 120
                                horizontalAlignment: Text.AlignRight
                            }
                            Text {
                                anchors.verticalCenter: parent.verticalCenter
                                text: modelData.lastPlayedText
                                color: Theme.textMute
                                font.family: Theme.fBody
                                font.pixelSize: 13
                                width: 124
                                elide: Text.ElideRight
                                horizontalAlignment: Text.AlignRight
                            }
                        }
                    }
                }
            }
        }
    }
}
