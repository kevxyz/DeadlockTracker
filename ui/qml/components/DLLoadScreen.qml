import QtQuick
import "../theme"

// Pantalla de arranque: marca animada sobre el fondo del tema y barra indeterminada.
// Se funde al cargar la primera pantalla; con "Reducir movimiento" queda estatica.
Item {
    id: root
    objectName: "bootScreen"
    property bool active: true
    readonly property bool moving: active && Theme.motion

    Rectangle {
        anchors.fill: parent
        color: Theme.bg0
    }
    DLBackdrop {
        anchors.fill: parent
        opacity: 0.9
    }

    // arte del heroe del tema, grande y flotando despacio
    Image {
        id: heroArt
        visible: source != "" && Theme.effects
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        height: Math.round(parent.height * 0.92)
        width: Math.round(Math.min(parent.width * 0.42, height))
        source: Theme.heroArt
        fillMode: Image.PreserveAspectFit
        horizontalAlignment: Image.AlignRight
        verticalAlignment: Image.AlignBottom
        asynchronous: true
        cache: true
        smooth: true
        opacity: 0.62
        transform: Translate { id: artFloat; y: 0 }
        SequentialAnimation on scale {
            running: root.moving && Theme.effects
            loops: Animation.Infinite
            NumberAnimation { from: 1.0; to: 1.025; duration: 3400; easing.type: Easing.InOutSine }
            NumberAnimation { from: 1.025; to: 1.0; duration: 3400; easing.type: Easing.InOutSine }
        }
        SequentialAnimation {
            running: root.moving && Theme.effects
            loops: Animation.Infinite
            NumberAnimation { target: artFloat; property: "y"; from: 10; to: -10; duration: 4200; easing.type: Easing.InOutSine }
            NumberAnimation { target: artFloat; property: "y"; from: -10; to: 10; duration: 4200; easing.type: Easing.InOutSine }
        }
    }
    // fundido para que la marca se lea sobre el arte
    Rectangle {
        visible: heroArt.visible
        anchors.right: parent.right
        anchors.top: parent.top
        anchors.bottom: parent.bottom
        width: Math.round(parent.width * 0.46)
        gradient: Gradient {
            orientation: Gradient.Horizontal
            GradientStop { position: 0.0; color: Theme.alpha(Theme.bg0, 0.95) }
            GradientStop { position: 0.55; color: Theme.alpha(Theme.bg0, 0.35) }
            GradientStop { position: 1.0; color: "transparent" }
        }
    }

    Column {
        anchors.centerIn: parent
        spacing: 14
        width: Math.min(parent.width - 80, 520)

        Item {
            anchors.horizontalCenter: parent.horizontalCenter
            width: 78
            height: 78

            Rectangle {
                anchors.fill: parent
                radius: 18
                color: Theme.alpha(Theme.accentDeep, 0.45)
                border.color: Theme.alpha(Theme.accent, 0.6)
                border.width: 1
                SequentialAnimation on scale {
                    running: root.moving && Theme.effects
                    loops: Animation.Infinite
                    NumberAnimation { from: 0.98; to: 1.02; duration: 1800; easing.type: Easing.InOutSine }
                    NumberAnimation { from: 1.02; to: 0.98; duration: 1800; easing.type: Easing.InOutSine }
                }
            }
            Rectangle {
                anchors.centerIn: parent
                width: 30
                height: 30
                rotation: 45
                color: "transparent"
                border.color: Theme.highlight
                border.width: 2
                SequentialAnimation on rotation {
                    running: root.moving
                    loops: Animation.Infinite
                    NumberAnimation { from: 45; to: 405; duration: 5200; easing.type: Easing.InOutSine }
                }
            }
            DLIcon {
                anchors.centerIn: parent
                name: Theme.emblem
                size: 26
                tint: Theme.highlight
                SequentialAnimation on opacity {
                    running: root.moving
                    loops: Animation.Infinite
                    NumberAnimation { from: 0.6; to: 1.0; duration: 900; easing.type: Easing.InOutSine }
                    NumberAnimation { from: 1.0; to: 0.6; duration: 900; easing.type: Easing.InOutSine }
                }
            }
        }
        Text {
            anchors.horizontalCenter: parent.horizontalCenter
            text: "DEADLOCK"
            color: Theme.text
            font.family: Theme.fDisplay
            font.pixelSize: 38
            font.letterSpacing: 5
        }
        DLOrnament {
            anchors.horizontalCenter: parent.horizontalCenter
            width: 220
            height: 10
            tint: Theme.brass
        }
        Text {
            anchors.horizontalCenter: parent.horizontalCenter
            text: "LEDGER"
            color: Theme.accent
            font.family: Theme.fBody
            font.weight: Font.Bold
            font.pixelSize: 14
            font.letterSpacing: 7
        }
        Item {
            anchors.horizontalCenter: parent.horizontalCenter
            width: 220
            height: 3
            Rectangle {
                anchors.fill: parent
                radius: 1.5
                color: Theme.alpha(Theme.text, 0.12)
            }
            Rectangle {
                id: bar
                width: 76
                height: parent.height
                radius: 1.5
                color: Theme.accent
                XAnimator on x {
                    from: -bar.width
                    to: 220
                    duration: 1200
                    loops: Animation.Infinite
                    running: root.moving
                    easing.type: Easing.InOutQuad
                }
            }
        }
    }
    MouseArea { anchors.fill: parent }
}
