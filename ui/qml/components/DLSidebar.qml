import QtQuick
import Deadlock 1.0
import "../theme"

// Navegacion lateral: marca, 7 secciones (Ctrl+1..7), cifra de seccion gigante,
// ficha del jugador y pie. `collapsed` la reduce a solo iconos.
Rectangle {
    id: root
    property int currentIndex: 0
    property bool collapsed: false
    signal navRequested(int index)

    width: collapsed ? Theme.sidebarMiniW : Theme.sidebarW
    color: Theme.bg1
    clip: true
    Behavior on width {
        enabled: Theme.motion
        NumberAnimation { duration: Theme.durBase; easing.type: Easing.OutCubic }
    }

    readonly property var navModel: [
        { icon: "dashboard", text: qsTr("Resumen"), hint: "Ctrl+1" },
        { icon: "history", text: qsTr("Historial"), hint: "Ctrl+2" },
        { icon: "heroes", text: qsTr("Héroes"), hint: "Ctrl+3" },
        { icon: "trends", text: qsTr("Tendencias"), hint: "Ctrl+4" },
        { icon: "users", text: qsTr("Amigos"), hint: "Ctrl+5" },
        { icon: "patches", text: qsTr("Parches"), hint: "Ctrl+6" },
        { icon: "settings", text: qsTr("Ajustes"), hint: "Ctrl+7" }
    ]

    // leve degradado vertical y filete derecho
    Rectangle {
        anchors.fill: parent
        gradient: Gradient {
            GradientStop { position: 0.0; color: Theme.alpha(Theme.accentDeep, 0.20) }
            GradientStop { position: 0.35; color: "transparent" }
            GradientStop { position: 1.0; color: Theme.alpha(Theme.bg0, 0.6) }
        }
    }
    Rectangle {
        anchors.right: parent.right
        anchors.top: parent.top
        anchors.bottom: parent.bottom
        width: 1
        color: Theme.alpha(Theme.brass, 0.30)
    }

    // ------------------------------------------------------------- marca
    Item {
        id: brand
        x: 0; y: 22
        width: parent.width
        height: 46

        Item {
            x: root.collapsed ? Math.round((brand.width - 44) / 2) : 22
            width: 44; height: 44
            DLFrame {
                anchors.fill: parent
                cut: 10
                fillTop: Theme.alpha(Theme.accentDeep, 0.75)
                fillBottom: Theme.panelDeep
                line: Theme.alpha(Theme.accent, 0.65)
                showAccent: false
            }
            DLIcon {
                anchors.centerIn: parent
                name: Theme.emblem
                size: 24
                tint: Theme.highlight
                SequentialAnimation on scale {
                    running: Theme.effects && Theme.motion && root.visible
                    loops: Animation.Infinite
                    NumberAnimation { from: 0.92; to: 1.06; duration: 1900; easing.type: Easing.InOutSine }
                    NumberAnimation { from: 1.06; to: 0.92; duration: 1900; easing.type: Easing.InOutSine }
                }
                SequentialAnimation on opacity {
                    running: Theme.effects && Theme.motion && root.visible
                    loops: Animation.Infinite
                    NumberAnimation { from: 0.7; to: 1.0; duration: 1900; easing.type: Easing.InOutSine }
                    NumberAnimation { from: 1.0; to: 0.7; duration: 1900; easing.type: Easing.InOutSine }
                }
            }
        }
        Column {
            visible: !root.collapsed
            anchors.left: parent.left
            anchors.leftMargin: 78
            anchors.verticalCenter: parent.verticalCenter
            spacing: 1
            Text {
                text: "DEADLOCK"
                color: Theme.text
                font.family: Theme.fDisplay
                font.pixelSize: 23
                font.letterSpacing: 2.2
            }
            Row {
                spacing: 6
                Rectangle { width: 14; height: 1; color: Theme.accent; anchors.verticalCenter: parent.verticalCenter }
                Text {
                    text: "TRACKER"
                    color: Theme.accent
                    font.family: Theme.fBody
                    font.weight: Font.Bold
                    font.pixelSize: 13
                    font.letterSpacing: 3.2
                }
            }
        }
    }

    Rectangle {
        id: brandRule
        x: root.collapsed ? 12 : 22
        y: brand.y + brand.height + 16
        width: parent.width - (root.collapsed ? 24 : 44)
        height: 1
        color: Theme.alpha(Theme.brass, 0.45)
        Rectangle { width: 34; height: 1; color: Theme.accent }
    }

    // ------------------------------------------------------------- navegacion
    Column {
        x: root.collapsed ? 8 : 10
        y: brandRule.y + 16
        width: parent.width - (root.collapsed ? 16 : 20)
        spacing: 3

        Repeater {
            model: root.navModel
            DLTab {
                width: parent.width
                order: index
                text: modelData.text
                icon: modelData.icon
                hint: modelData.hint
                collapsed: root.collapsed
                active: index === root.currentIndex
                onClicked: root.navRequested(index)
            }
        }
    }

    // cifra gigante de la seccion activa (marca de agua editorial)
    Text {
        visible: !root.collapsed
        anchors.right: parent.right
        anchors.rightMargin: -6
        anchors.bottom: bottomCol.top
        anchors.bottomMargin: 4
        text: ("0" + (root.currentIndex + 1)).slice(-2)
        color: Theme.alpha(Theme.text, 0.045)
        font.family: Theme.fNum
        font.weight: Font.Bold
        font.pixelSize: 190
        lineHeight: 0.8
    }

    // ------------------------------------------------------------- jugador + pie
    Column {
        id: bottomCol
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        anchors.leftMargin: root.collapsed ? 8 : 20
        anchors.rightMargin: root.collapsed ? 8 : 20
        anchors.bottomMargin: 14
        spacing: 12

        Rectangle {
            width: parent.width
            height: 1
            color: Theme.alpha(Theme.brass, 0.45)
        }

        // aviso cuando se esta viendo el perfil de otro jugador
        Rectangle {
            visible: App.viewingOther && !root.collapsed
            width: parent.width
            height: 40
            radius: Theme.radiusSm
            color: Theme.alpha(Theme.gold, 0.13)
            border.color: Theme.alpha(Theme.gold, 0.5)
            border.width: 1
            Row {
                anchors.left: parent.left
                anchors.leftMargin: 10
                anchors.right: parent.right
                anchors.rightMargin: 8
                anchors.verticalCenter: parent.verticalCenter
                spacing: 8
                Rectangle {
                    width: 7; height: 7; rotation: 45
                    color: Theme.gold
                    anchors.verticalCenter: parent.verticalCenter
                }
                Text {
                    width: parent.width - 7 - 8 - backBtn.width - 16
                    text: qsTr("Viendo otro perfil")
                    color: Theme.gold
                    font.family: Theme.fBody
                    font.weight: Font.DemiBold
                    font.pixelSize: 13
                    elide: Text.ElideRight
                    anchors.verticalCenter: parent.verticalCenter
                }
                DLButton {
                    id: backBtn
                    compact: true
                    icon: "chevron-left"
                    text: qsTr("El mío")
                    onClicked: App.backToMe()
                }
            }
        }
        DLButton {
            visible: App.viewingOther && root.collapsed
            anchors.horizontalCenter: parent.horizontalCenter
            compact: true
            icon: "chevron-left"
            text: ""
            onClicked: App.backToMe()
        }

        Row {
            id: playerRow
            width: parent.width
            spacing: 12

            Item {
                x: root.collapsed ? Math.round((playerRow.width - width) / 2) : 0
                width: 48; height: 48
                readonly property bool hasAvatar: App.profileAvatar !== "" && !App.privacyMode
                DLSurface {
                    visible: !parent.hasAvatar
                    anchors.fill: parent
                    corner: 12
                    fillTop: Theme.alpha(Theme.accentDeep, 0.5)
                    fillBottom: Theme.panelDeep
                    line: Theme.alpha(Theme.accent, 0.5)
                    showAccent: false
                }
                DLIcon {
                    visible: !parent.hasAvatar
                    anchors.centerIn: parent
                    name: "user"
                    size: 20
                    tint: App.profileName !== "" ? Theme.highlight : Theme.accent
                }
                // foto de perfil de Steam
                Item {
                    visible: parent.hasAvatar
                    anchors.fill: parent
                    Rectangle {
                        anchors.fill: parent
                        radius: 10
                        color: Theme.panelDeep
                        border.color: Theme.accent
                        border.width: 1
                    }
                    Image {
                        anchors.fill: parent
                        anchors.margins: 2
                        source: App.profileAvatar
                        sourceSize.width: 96
                        sourceSize.height: 96
                        fillMode: Image.PreserveAspectCrop
                        asynchronous: true
                        cache: false
                        smooth: true
                        visible: status === Image.Ready
                        opacity: status === Image.Ready ? 1 : 0
                        Behavior on opacity {
                            enabled: Theme.motion
                            NumberAnimation { duration: Theme.durSlow; easing.type: Easing.OutCubic }
                        }
                    }
                    Rectangle {
                        anchors.left: parent.left
                        anchors.right: parent.right
                        anchors.bottom: parent.bottom
                        height: 2
                        color: Theme.accent
                        opacity: 0.85
                    }
                }
            }
            Column {
                visible: !root.collapsed
                width: parent.width - 60
                anchors.verticalCenter: parent.verticalCenter
                spacing: 1
                Text {
                    width: parent.width
                    text: App.maskName(App.profileName) !== "" ? App.maskName(App.profileName) : qsTr("Jugador")
                    color: Theme.text
                    font.family: Theme.fDisplay
                    font.pixelSize: 17
                    font.letterSpacing: 0.6
                    elide: Text.ElideRight
                }
                Text {
                    text: App.playerHandle
                    color: Theme.textDim
                    font.family: Theme.fNum
                    font.pixelSize: 14
                    font.letterSpacing: 0.5
                }
                Text {
                    width: parent.width
                    text: App.syncStatus
                    color: App.offline ? Theme.lossLight : Theme.accent
                    font.family: Theme.fBody
                    font.pixelSize: 13
                    elide: Text.ElideRight
                }
            }
        }

        Text {
            visible: !root.collapsed
            width: parent.width
            horizontalAlignment: Text.AlignHCenter
            wrapMode: Text.WordWrap
            text: "v" + App.appVersion + " · " + qsTr("Proyecto fan, no afiliado a Valve")
            color: Theme.textMute
            font.family: Theme.fBody
            font.pixelSize: 13
            lineHeight: 1.1
        }
    }
}
