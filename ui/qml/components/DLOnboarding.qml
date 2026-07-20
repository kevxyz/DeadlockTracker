import QtQuick
import Deadlock 1.0
import "../theme"

// Asistente de primer arranque: busca la cuenta de Steam del usuario y carga sus partidas.
Item {
    id: root
    property bool attempted: false
    property int step: 0   // 0 = bienvenida e idioma, 1 = buscar cuenta
    readonly property var results: App.playerResults
    readonly property bool searching: App.searchingPlayers
    readonly property string query: searchField.text.trim()
    readonly property bool canUseId: /^(\d{5,}|\[U:1:\d+\]|https?:\/\/steamcommunity\.com\/.+)$/i.test(root.query)

    function runSearch() {
        if (root.query === "") {
            searchField.forceActiveFocus()
            return
        }
        root.attempted = true
        App.searchPlayer(root.query)
    }

    Component.onCompleted: {
        if (root.step === 1) searchField.forceActiveFocus()
    }

    Rectangle {
        anchors.fill: parent
        color: Theme.alpha(Theme.bg0, 0.95)
    }
    // planos diagonales de fondo
    Rectangle {
        visible: Theme.effects
        x: parent.width - 460; y: -160
        width: 230; height: parent.height + 320
        rotation: 24
        color: Theme.alpha(Theme.accentDeep, 0.35)
    }
    Rectangle {
        visible: Theme.effects
        x: parent.width - 360; y: -160
        width: 2; height: parent.height + 320
        rotation: 24
        color: Theme.alpha(Theme.accent, 0.3)
    }
    Rectangle {
        anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top
        height: 1
        color: Theme.alpha(Theme.brass, 0.4)
    }

    // ---------------------------------------------------------- paso 0: bienvenida e idioma
    Column {
        id: welcomePanel
        opacity: root.step === 0 ? 1 : 0
        visible: opacity > 0
        anchors.centerIn: parent
        anchors.verticalCenterOffset: -8
        width: Math.min(parent.width - 96, 820)
        spacing: 0
        transform: Translate {
            x: root.step === 0 ? 0 : -20
            Behavior on x {
                enabled: Theme.motion
                NumberAnimation { duration: Theme.durBase; easing.type: Easing.OutCubic }
            }
        }
        Behavior on opacity {
            enabled: Theme.motion
            NumberAnimation { duration: Theme.durBase; easing.type: Easing.OutCubic }
        }

        Row {
            spacing: 10
            Rectangle { width: 26; height: 2; color: Theme.gold; anchors.verticalCenter: parent.verticalCenter }
            Text {
                text: qsTr("Bienvenido").toUpperCase()
                color: Theme.gold
                font.family: Theme.fBody
                font.weight: Font.Bold
                font.pixelSize: 13
                font.letterSpacing: 3.2
            }
        }
        Item { width: 1; height: 10 }
        Text {
            width: parent.width
            text: qsTr("Deadlock Tracker").toUpperCase()
            color: Theme.text
            font.family: Theme.fDisplay
            font.pixelSize: 44
            font.letterSpacing: 2.0
            wrapMode: Text.NoWrap
            elide: Text.ElideRight
        }
        Item { width: 1; height: 12 }
        DLOrnament { width: 300; height: 10; tint: Theme.brass }
        Item { width: 1; height: 14 }
        Text {
            width: Math.min(parent.width, 680)
            text: qsTr("Sigue tu historial de Deadlock, revisa tus héroes y tendencias, y entiende cada partida. Solo hacen falta unos segundos para empezar.")
            color: Theme.textDim
            font.family: Theme.fBody
            font.pixelSize: Theme.fsBody
            wrapMode: Text.WordWrap
            lineHeight: 1.25
        }
        Item { width: 1; height: 18 }

        Column {
            width: parent.width
            spacing: 10
            Repeater {
                model: [
                    { icon: "history", title: qsTr("Historial completo"), text: qsTr("Filtra por héroe, modo, resultado o jugador y abre el detalle de cada partida.") },
                    { icon: "trends", title: qsTr("Tendencias y rango"), text: qsTr("Winrate, KDA, souls por minuto, horarios de juego y progreso de rango.") },
                    { icon: "users", title: qsTr("Equipos y jugadores"), text: qsTr("Mira quién jugó contigo, compara estadísticas y abre el perfil de cualquier jugador.") }
                ]
                Row {
                    width: parent.width
                    spacing: 14
                    DLIcon {
                        name: modelData.icon
                        size: 18
                        tint: Theme.accent
                        anchors.verticalCenter: parent.verticalCenter
                    }
                    Column {
                        width: parent.width - 32
                        spacing: 1
                        Text {
                            width: parent.width
                            text: modelData.title
                            color: Theme.text
                            font.family: Theme.fBody
                            font.weight: Font.DemiBold
                            font.pixelSize: 15
                        }
                        Text {
                            width: parent.width
                            text: modelData.text
                            color: Theme.textDim
                            font.family: Theme.fBody
                            font.pixelSize: 13
                            wrapMode: Text.WordWrap
                        }
                    }
                }
            }
        }
        Item { width: 1; height: 22 }

        Row {
            spacing: 14
            Text {
                anchors.verticalCenter: parent.verticalCenter
                text: qsTr("Idioma de la interfaz")
                color: Theme.textDim
                font.family: Theme.fBody
                font.pixelSize: 14
            }
            DLSelect {
                width: 168
                options: [{ code: "en", label: "English" }, { code: "es", label: "Español" }]
                currentIndex: App.language === "es" ? 1 : 0
                onActivated: function(index) { App.setLanguage(options[index].code) }
            }
        }
        Item { width: 1; height: 22 }
        DLButton {
            kind: "primary"
            icon: "chevron-right"
            text: qsTr("Empezar")
            onClicked: {
                root.step = 1
                searchField.forceActiveFocus()
            }
        }
    }

    // ---------------------------------------------------------- paso 1: buscar cuenta
    Column {
        id: panel
        opacity: root.step === 1 ? 1 : 0
        visible: opacity > 0
        anchors.centerIn: parent
        anchors.verticalCenterOffset: -8
        width: Math.min(parent.width - 96, 820)
        spacing: 0
        transform: Translate {
            x: root.step === 1 ? 0 : 20
            Behavior on x {
                enabled: Theme.motion
                NumberAnimation { duration: Theme.durBase; easing.type: Easing.OutCubic }
            }
        }
        Behavior on opacity {
            enabled: Theme.motion
            NumberAnimation { duration: Theme.durBase; easing.type: Easing.OutCubic }
        }

        Row {
            spacing: 10
            Rectangle { width: 26; height: 2; color: Theme.gold; anchors.verticalCenter: parent.verticalCenter }
            Text {
                text: qsTr("Bienvenido").toUpperCase()
                color: Theme.gold
                font.family: Theme.fBody
                font.weight: Font.Bold
                font.pixelSize: 13
                font.letterSpacing: 3.2
            }
        }
        Item { width: 1; height: 10 }
        Text {
            width: parent.width
            text: qsTr("Encuentra tu cuenta de Steam").toUpperCase()
            color: Theme.text
            font.family: Theme.fDisplay
            font.pixelSize: 44
            font.letterSpacing: 2.0
            wrapMode: Text.NoWrap
            elide: Text.ElideRight
        }
        Item { width: 1; height: 12 }
        DLOrnament { width: 300; height: 10; tint: Theme.brass }
        Item { width: 1; height: 14 }
        Text {
            width: Math.min(parent.width, 660)
            text: qsTr("Deadlock Tracker lee tu historial de partidas de deadlock-api.com. Busca tu nombre de Steam o pega la URL de tu perfil, tu SteamID64 o tu ID de cuenta.")
            color: Theme.textDim
            font.family: Theme.fBody
            font.pixelSize: Theme.fsBody
            wrapMode: Text.WordWrap
            lineHeight: 1.25
        }
        Item { width: 1; height: 24 }

        // ---------------------------------------------------------- busqueda
        Row {
            width: parent.width
            spacing: 12
