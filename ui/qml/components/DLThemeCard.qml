import QtQuick
import Deadlock 1.0
import "../theme"

// Tarjeta de tema: retrato del heroe, miniatura de paleta, emblema, nombre y tono.
Item {
    id: root
    property string themeId: ""
    property string themeName: ""
    property string mood: ""
    property string emblemName: ""
    property string heroSource: ""
    property string logoSource: ""
    property color cardBg: Theme.bg0
    property color swPanel: Theme.panel
    property color swAccent: Theme.accent
    property color swGold: Theme.gold
    property color swText: Theme.text
    property bool selected: false
    signal picked(string id)

    width: 200
    height: 108
    activeFocusOnTab: true
    Accessible.role: Accessible.Button
    Accessible.name: themeName
    Accessible.description: mood
    Accessible.onPressAction: root.picked(root.themeId)

    readonly property bool hovered: mouse.containsMouse

    Rectangle {
        id: card
        anchors.fill: parent
        radius: Theme.radius
        color: root.cardBg
        border.width: 1
        border.color: root.selected
            ? Theme.alpha(Theme.accent, 0.95)
            : (root.hovered ? Theme.alpha(Theme.accent, 0.55) : Theme.alpha(Theme.text, 0.10))
        clip: true
        Behavior on border.color {
            enabled: Theme.motion
            ColorAnimation { duration: Theme.durFast }
        }

        // retrato del heroe del tema
        Image {
            id: hero
            anchors.top: parent.top
            anchors.bottom: parent.bottom
            anchors.right: parent.right
            width: Math.round(parent.width * 0.48)
            source: root.heroSource
            fillMode: Image.PreserveAspectCrop
            horizontalAlignment: Image.AlignHCenter
            verticalAlignment: Image.AlignTop
            asynchronous: true
            cache: true
            smooth: true
            opacity: root.selected ? 0.98 : (root.hovered ? 0.9 : 0.72)
            scale: root.hovered ? 1.06 : 1.0
            transformOrigin: Item.Bottom
            Behavior on opacity {
                enabled: Theme.motion
                NumberAnimation { duration: Theme.durBase; easing.type: Easing.OutCubic }
            }
            Behavior on scale {
                enabled: Theme.motion
                NumberAnimation { duration: Theme.durBase; easing.type: Easing.OutCubic }
            }
        }
        // fundido para que el texto se lea sobre el retrato
        Rectangle {
            anchors.fill: parent
            gradient: Gradient {
                orientation: Gradient.Horizontal
                GradientStop { position: 0.0; color: root.cardBg }
                GradientStop { position: 0.46; color: Theme.alpha(root.cardBg, 0.94) }
                GradientStop { position: 0.72; color: Theme.alpha(root.cardBg, 0.35) }
                GradientStop { position: 1.0; color: "transparent" }
            }
        }
        // velo inferior con el tono del tema
        Rectangle {
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.bottom: parent.bottom
            height: 34
            gradient: Gradient {
                GradientStop { position: 0.0; color: "transparent" }
                GradientStop { position: 1.0; color: Theme.alpha(root.cardBg, 0.82) }
            }
        }

        // emblema y paleta arriba a la izquierda
        Item {
            id: emblemBox
            x: 12
            y: 12
            width: 20
            height: 20
            DLIcon {
                anchors.fill: parent
                name: root.emblemName
                tint: root.swGold
            }
        }
        Row {
            anchors.left: emblemBox.right
            anchors.leftMargin: 8
            anchors.verticalCenter: emblemBox.verticalCenter
            spacing: 3
            Repeater {
                model: [root.swAccent, root.swGold, root.swText, root.swPanel]
                Rectangle {
                    width: 12
                    height: 4
                    radius: 2
                    color: modelData
                    border.width: 1
                    border.color: Theme.alpha(Theme.highlight, 0.25)
                }
            }
        }

        Column {
            anchors.left: parent.left
            anchors.leftMargin: 12
            anchors.right: parent.right
            anchors.rightMargin: Math.round(parent.width * 0.42)
            anchors.bottom: parent.bottom
            anchors.bottomMargin: 12
            spacing: 2

            Item {
                width: parent.width
                height: 20
                Text {
                    visible: root.logoSource === ""
                    width: parent.width
                    text: root.themeName
                    color: root.selected ? Theme.highlight : Theme.text
                    font.family: Theme.fBody
                    font.weight: Font.Bold
                    font.pixelSize: 16
                    elide: Text.ElideRight
                }
                Image {
                    visible: root.logoSource !== ""
                    width: parent.width
                    height: 20
                    source: root.logoSource
                    fillMode: Image.PreserveAspectFit
                    horizontalAlignment: Image.AlignLeft
                    verticalAlignment: Image.AlignVCenter
                    asynchronous: true
                    cache: true
                    smooth: true
                }
            }
            Text {
                width: parent.width
                text: root.mood
                color: Theme.textDim
                font.family: Theme.fBody
                font.pixelSize: 12
                elide: Text.ElideRight
            }
        }

        // marca de seleccion
        Item {
            visible: root.selected
            anchors.right: parent.right
            anchors.top: parent.top
            anchors.rightMargin: 8
            anchors.topMargin: 8
            width: 22
            height: 22
            Rectangle {
                anchors.fill: parent
                radius: 11
                color: Theme.alpha(Theme.bg0, 0.88)
                border.width: 1
                border.color: Theme.alpha(Theme.accent, 0.9)
            }
            DLIcon {
                anchors.centerIn: parent
                name: "check"
                size: 13
                tint: Theme.accent
            }
        }
    }

    Rectangle {
        anchors.fill: parent
        anchors.margins: -2
        radius: Theme.radius + 2
        color: "transparent"
        border.color: Theme.highlight
        border.width: 2
        visible: root.activeFocus
    }

    MouseArea {
        id: mouse
        anchors.fill: parent
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        onEntered: Audio.play("hover_card")
        onClicked: root.picked(root.themeId)
    }
    Keys.onReturnPressed: root.picked(root.themeId)
    Keys.onSpacePressed: root.picked(root.themeId)
}
