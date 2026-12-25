import QtQuick
import "../theme"

// Efectos animados del fondo segun el heroe del tema activo.
// Cada grupo usa formas vectoriales/iconos SVG nitidos y solo corre en el tema activo.
// Con "Reducir movimiento" o Modo rendimiento no se muestra ninguno.
Item {
    id: root
    anchors.fill: parent
    readonly property bool active: Theme.effects && Theme.motion && !Theme.suspended && root.visible

    // ======================================================== GREY TALON: plumas y flechas
    Item {
        id: feathersGroup
        anchors.fill: parent
        visible: root.active && Theme.effect === "feathers"
        Repeater {
            model: 9
            Item {
                width: sz
                height: sz
                readonly property int sz: 14 + (index % 3) * 4
                x: ((index * 43 + 11) % 100) / 100 * root.width
                property real sway: 0
                opacity: 0.38
                DLIcon {
                    anchors.fill: parent
                    name: "leaf"
                    tint: index % 2 === 0 ? Theme.accentSoft : Theme.gold
                    rotation: -20 + (index % 4) * 14
                    opacity: 0.8
                }
                NumberAnimation on y {
                    running: feathersGroup.visible
                    loops: Animation.Infinite
                    from: -30 - (index % 4) * 50
                    to: root.height + 30
                    duration: 10000 + (index % 5) * 2200
                    easing.type: Easing.Linear
                }
                SequentialAnimation on sway {
                    running: feathersGroup.visible
                    loops: Animation.Infinite
                    NumberAnimation { from: -22; to: 22; duration: 3200 + (index % 3) * 700; easing.type: Easing.InOutSine }
                    NumberAnimation { from: 22; to: -22; duration: 3200 + (index % 3) * 700; easing.type: Easing.InOutSine }
                }
                transform: Translate { x: sway }
            }
        }
        Repeater {
            model: 4
            Rectangle {
                id: arrowStreak
                width: 58
                height: 2
                radius: 1
                color: Theme.alpha(Theme.gold, 0.5)
                rotation: 28
                y: root.height * (0.14 + index * 0.17)
                opacity: 0
                transform: Translate { id: arrowShift }
                ParallelAnimation {
                    running: feathersGroup.visible
                    loops: Animation.Infinite
                    PauseAnimation { duration: index * 1700 }
                    NumberAnimation { target: arrowShift; property: "x"; from: -140; to: root.width + 140; duration: 2300; easing.type: Easing.OutCubic }
                    NumberAnimation { target: arrowShift; property: "y"; from: 70; to: -190; duration: 2300; easing.type: Easing.OutCubic }
                    SequentialAnimation {
                        NumberAnimation { target: arrowStreak; property: "opacity"; from: 0; to: 0.6; duration: 180 }
                        NumberAnimation { target: arrowStreak; property: "opacity"; to: 0; duration: 1400 }
                    }
                }
            }
        }
    }

    // ======================================================== REM: sueno, estrellas y helpers
    Item {
        id: dreamGroup
        anchors.fill: parent
        visible: root.active && Theme.effect === "dream"
        Repeater {
            model: 12
            Item {
                width: sz
                height: sz
                readonly property int sz: 10 + (index % 4) * 3
                x: ((index * 59 + 7) % 100) / 100 * root.width
                property real twinkle: 0.2
                transform: Translate { x: 0 }
                DLIcon {
                    anchors.fill: parent
                    name: "stars"
                    tint: index % 3 === 0 ? Theme.gold : Theme.accentSoft
                }
                opacity: twinkle
                SequentialAnimation on twinkle {
                    running: dreamGroup.visible
                    loops: Animation.Infinite
                    PauseAnimation { duration: index * 320 }
                    NumberAnimation { from: 0.15; to: 0.75; duration: 1800 + (index % 4) * 500; easing.type: Easing.InOutSine }
                    NumberAnimation { from: 0.75; to: 0.15; duration: 1800 + (index % 4) * 500; easing.type: Easing.InOutSine }
                }
                NumberAnimation on y {
                    running: dreamGroup.visible
                    loops: Animation.Infinite
                    from: root.height * (((index * 31 + 13) % 100) / 100)
                    to: -24
                    duration: 18000 + (index % 5) * 3000
                    easing.type: Easing.Linear
                }
            }
        }
        Repeater {
            model: 4
            Item {
                width: sz
                height: sz
                readonly property int sz: 24 + (index % 2) * 8
                x: root.width * (0.12 + index * 0.24)
                y: root.height * (0.24 + (index % 2) * 0.30)
                property real bob: 0
                transform: Translate { x: 0; y: bob }
                DLIcon {
                    anchors.fill: parent
                    name: "helper"
                    tint: index % 2 === 0 ? Theme.accentSoft : Theme.gold
                    opacity: 0.34
                }
                SequentialAnimation on bob {
                    running: dreamGroup.visible
                    loops: Animation.Infinite
                    PauseAnimation { duration: index * 700 }
                    NumberAnimation { from: 40; to: -50; duration: 7000 + index * 900; easing.type: Easing.InOutSine }
                    NumberAnimation { from: -50; to: 40; duration: 7000 + index * 900; easing.type: Easing.InOutSine }
                }
            }
        }
        Repeater {
            model: 3
            Rectangle {
                width: 42 + index * 22
                height: width
                radius: width / 2
                color: "transparent"
                border.width: 1
                border.color: Theme.alpha(Theme.accentSoft, 0.20)
                x: root.width * (0.2 + index * 0.28)
                property real bubble: 0
                opacity: bubble
                SequentialAnimation on bubble {
                    running: dreamGroup.visible
                    loops: Animation.Infinite
                    PauseAnimation { duration: index * 1800 }
                    NumberAnimation { from: 0; to: 0.7; duration: 1200; easing.type: Easing.OutCubic }
                    NumberAnimation { from: 0.7; to: 0; duration: 4200; easing.type: Easing.InCubic }
                }
                NumberAnimation on y {
                    running: dreamGroup.visible
                    loops: Animation.Infinite
                    from: root.height * 0.85
                    to: -80
                    duration: 12000 + index * 3200
                    easing.type: Easing.Linear
                }
            }
        }
    }

    // ======================================================== INFERNUS: fuego y brasas
    Item {
        id: fireGroup
        anchors.fill: parent
        visible: root.active && Theme.effect === "fire"
        Repeater {
            model: 8
            Item {
                width: sz
                height: sz
                readonly property int sz: 20 + (index % 3) * 8
                x: ((index * 41 + 9) % 100) / 100 * root.width
                property real puff: 0
                DLIcon {
                    anchors.fill: parent
                    name: "flame"
                    tint: index % 2 === 0 ? Theme.accent : Theme.gold
                }
                opacity: puff
                SequentialAnimation on puff {
                    running: fireGroup.visible
                    loops: Animation.Infinite
                    PauseAnimation { duration: index * 420 }
                    NumberAnimation { from: 0.0; to: 0.68; duration: 500; easing.type: Easing.OutCubic }
                    NumberAnimation { from: 0.68; to: 0.0; duration: 1500; easing.type: Easing.InCubic }
                }
                NumberAnimation on y {
                    running: fireGroup.visible
                    loops: Animation.Infinite
                    from: root.height * (0.70 + (index % 3) * 0.08)
                    to: root.height * 0.14 - (index % 3) * 40
                    duration: 4800 + (index % 4) * 900
                    easing.type: Easing.OutCubic
                }
            }
        }
        Repeater {
            model: 18
            Rectangle {
                width: 2 + (index % 3)
                height: width
                radius: width / 2
                color: index % 2 === 0 ? Theme.gold : Theme.accent
                x: ((index * 67 + 23) % 100) / 100 * root.width
                property real ember: 0
                opacity: ember
                SequentialAnimation on ember {
                    running: fireGroup.visible
                    loops: Animation.Infinite
                    PauseAnimation { duration: index * 260 }
                    NumberAnimation { from: 0; to: 0.75; duration: 400 }
                    NumberAnimation { from: 0.75; to: 0; duration: 1700 }
                }
                NumberAnimation on y {
                    running: fireGroup.visible
                    loops: Animation.Infinite
                    from: root.height * 0.94
                    to: root.height * (0.18 + (index % 4) * 0.12)
                    duration: 3600 + (index % 5) * 800
                    easing.type: Easing.OutCubic
                }
            }
        }
        // resplandor caliente inferior
        Rectangle {
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.bottom: parent.bottom
            height: Math.round(root.height * 0.30)
            gradient: Gradient {
                GradientStop { position: 0.0; color: "transparent" }
                GradientStop { position: 1.0; color: Theme.alpha(Theme.accent, 0.10) }
            }
            SequentialAnimation on opacity {
                running: fireGroup.visible
                loops: Animation.Infinite
                NumberAnimation { from: 0.55; to: 1.0; duration: 1600; easing.type: Easing.InOutSine }
                NumberAnimation { from: 1.0; to: 0.55; duration: 1600; easing.type: Easing.InOutSine }
            }
        }
    }

    // ======================================================== HAZE: humo violeta
    Item {
        id: smokeGroup
        anchors.fill: parent
        visible: root.active && Theme.effect === "smoke"
        Repeater {
            model: 9
            Rectangle {
                width: 200 + (index % 4) * 70
                height: Math.round(width * 0.55)
                radius: width / 2
                color: index % 3 === 0 ? Theme.alpha(Theme.gold, 0.055) : Theme.alpha(Theme.accent, 0.06)
                x: ((index * 61 + 5) % 100) / 100 * root.width - width / 2
                y: ((index * 37 + 14) % 100) / 100 * root.height - height / 2
                property real driftX: 0
                property real driftY: 0
                property real breathe: 1
                scale: breathe
                opacity: 0
                transform: Translate { x: driftX; y: driftY }
                SequentialAnimation on driftX {
                    running: smokeGroup.visible
                    loops: Animation.Infinite
                    NumberAnimation { from: -70; to: 70; duration: 12000 + (index % 4) * 2400; easing.type: Easing.InOutSine }
                    NumberAnimation { from: 70; to: -70; duration: 12000 + (index % 4) * 2400; easing.type: Easing.InOutSine }
                }
                SequentialAnimation on driftY {
                    running: smokeGroup.visible
                    loops: Animation.Infinite
                    NumberAnimation { from: 20; to: -40; duration: 9000 + (index % 3) * 2100; easing.type: Easing.InOutSine }
                    NumberAnimation { from: -40; to: 20; duration: 9000 + (index % 3) * 2100; easing.type: Easing.InOutSine }
                }
                SequentialAnimation on breathe {
                    running: smokeGroup.visible
                    loops: Animation.Infinite
                    NumberAnimation { from: 0.86; to: 1.18; duration: 7000 + (index % 4) * 1200; easing.type: Easing.InOutSine }
                    NumberAnimation { from: 1.18; to: 0.86; duration: 7000 + (index % 4) * 1200; easing.type: Easing.InOutSine }
                }
                SequentialAnimation on opacity {
                    running: smokeGroup.visible
                    loops: Animation.Infinite
                    PauseAnimation { duration: index * 700 }
                    NumberAnimation { from: 0.0; to: 1.0; duration: 2600; easing.type: Easing.InOutSine }
                    NumberAnimation { from: 1.0; to: 0.0; duration: 2600; easing.type: Easing.InOutSine }
                }
            }
        }
    }

    // ======================================================== WRAITH: cartas flotantes
    Item {
        id: cardsGroup
        anchors.fill: parent
        visible: root.active && Theme.effect === "cards"
        Repeater {
            model: 9
            Item {
                width: 38
                height: 54
                x: ((index * 47 + 6) % 100) / 100 * root.width
                y: root.height * 0.62
                property real lift: 0
                property real tilt: -14 + (index % 3) * 14
                opacity: 0
                visible: opacity > 0
                transform: Translate { y: lift; x: 0 }
                Rectangle {
                    anchors.fill: parent
                    radius: 5
                    color: Theme.alpha(Theme.panel, 0.82)
                    border.width: 1
                    border.color: Theme.alpha(Theme.gold, 0.62)
                    DLIcon {
                        anchors.centerIn: parent
                        name: index % 2 === 0 ? "diamond" : "soul"
                        size: 16
                        tint: Theme.gold
                        opacity: 0.92
                    }
                }
                SequentialAnimation on opacity {
                    running: cardsGroup.visible
                    loops: Animation.Infinite
                    PauseAnimation { duration: index * 950 }
                    NumberAnimation { from: 0; to: 0.88; duration: 1500; easing.type: Easing.OutCubic }
                    NumberAnimation { from: 0.88; to: 0; duration: 2000; easing.type: Easing.InCubic }
                }
                SequentialAnimation on lift {
                    running: cardsGroup.visible
                    loops: Animation.Infinite
                    PauseAnimation { duration: index * 950 }
                    NumberAnimation { from: 210; to: -110; duration: 5400; easing.type: Easing.InOutSine }
                }
                SequentialAnimation on rotation {
                    running: cardsGroup.visible
                    loops: Animation.Infinite
                    PauseAnimation { duration: index * 950 }
                    NumberAnimation { from: tilt - 14; to: tilt + 18; duration: 2700; easing.type: Easing.InOutSine }
                    NumberAnimation { from: tilt + 18; to: tilt - 14; duration: 2700; easing.type: Easing.InOutSine }
                }
            }
        }
    }

    // ======================================================== SEVEN: tormenta (lluvia y rayos)
    Item {
        id: stormGroup
        anchors.fill: parent
        visible: root.active && Theme.effect === "storm"
        Repeater {
            model: 18
            Rectangle {
                width: 1.6
                height: 30 + (index % 4) * 12
                radius: 1
                color: Theme.alpha(Theme.accentSoft, index % 3 === 0 ? 0.36 : 0.20)
                x: ((index * 53 + 9) % 100) / 100 * root.width + root.height * 0.10
                rotation: 14
                NumberAnimation on y {
                    running: stormGroup.visible
                    loops: Animation.Infinite
                    from: -80 - (index % 5) * 120
                    to: root.height + 80
                    duration: 800 + (index % 5) * 240
                    easing.type: Easing.Linear
                }
            }
        }
        Repeater {
            model: 3
            Item {
                id: boltWrap
                width: sz
                height: sz
                readonly property int sz: 54 + index * 18
                x: root.width * (0.16 + index * 0.28)
                y: root.height * (0.08 + (index % 2) * 0.14)
                opacity: 0
                DLIcon {
                    anchors.fill: parent
                    name: "bolt"
                    tint: Theme.highlight
                }
                SequentialAnimation on opacity {
                    running: stormGroup.visible
                    loops: Animation.Infinite
                    PauseAnimation { duration: 2400 + index * 2100 }
                    NumberAnimation { from: 0; to: 0.72; duration: 70 }
                    NumberAnimation { from: 0.72; to: 0.12; duration: 90 }
                    NumberAnimation { from: 0.12; to: 0.55; duration: 60 }
                    NumberAnimation { from: 0.55; to: 0; duration: 220 }
                    PauseAnimation { duration: 4200 + index * 1500 }
                }
            }
        }
    }

    // ======================================================== YAMATO: petalos y filos
    Item {
        id: petalsGroup
        anchors.fill: parent
        visible: root.active && Theme.effect === "petals"
        Repeater {
            model: 14
            Rectangle {
                width: 6
                height: 13
                radius: 3
                rotation: (index * 37) % 180
                color: index % 3 === 0 ? Theme.alpha(Theme.gold, 0.55) : Theme.alpha(Theme.accentSoft, 0.55)
                x: ((index * 71 + 13) % 100) / 100 * root.width
                property real sway: 0
                SequentialAnimation on sway {
                    running: petalsGroup.visible
                    loops: Animation.Infinite
                    NumberAnimation { from: -26; to: 26; duration: 3600 + (index % 4) * 700; easing.type: Easing.InOutSine }
                    NumberAnimation { from: 26; to: -26; duration: 3600 + (index % 4) * 700; easing.type: Easing.InOutSine }
                }
                transform: Translate { x: sway }
                NumberAnimation on y {
                    running: petalsGroup.visible
                    loops: Animation.Infinite
                    from: -40 - (index % 4) * 60
                    to: root.height + 40
                    duration: 8000 + (index % 6) * 1800
                    easing.type: Easing.Linear
                }
                RotationAnimator on rotation {
                    from: 0
                    to: 360
                    duration: 9000 + (index % 4) * 2600
                    loops: Animation.Infinite
                    running: petalsGroup.visible
                }
            }
        }
        Repeater {
            model: 2
            Rectangle {
                id: slash
                width: root.width * 0.42
                height: 2
                radius: 1
                rotation: -24
                color: Theme.highlight
                x: -root.width * 0.44
                y: root.height * (0.34 + index * 0.3)
                opacity: 0
                transform: Translate { id: slashShift }
                SequentialAnimation {
                    running: petalsGroup.visible
                    loops: Animation.Infinite
                    PauseAnimation { duration: 3200 + index * 4200 }
                    NumberAnimation { target: slash; property: "opacity"; from: 0; to: 0.32; duration: 160 }
                    ParallelAnimation {
                        NumberAnimation { target: slashShift; property: "x"; from: 0; to: root.width * 0.95; duration: 620; easing.type: Easing.OutCubic }
                        NumberAnimation { target: slashShift; property: "y"; from: 0; to: -root.height * 0.22; duration: 620; easing.type: Easing.OutCubic }
                        NumberAnimation { target: slash; property: "opacity"; from: 0.32; to: 0; duration: 620; easing.type: Easing.InCubic }
                    }
                    PauseAnimation { duration: 1600 }
                }
            }
        }
    }

    // ======================================================== KELVIN: hielo y nieve
    Item {
        id: iceGroup
        anchors.fill: parent
        visible: root.active && Theme.effect === "ice"
        Repeater {
            model: 22
            Item {
                width: sz
                height: sz
                readonly property int sz: 12 + (index % 4) * 5
                x: ((index * 57 + 13) % 100) / 100 * root.width
                property real sway: 0
                opacity: index % 3 === 0 ? 0.68 : 0.46
                transform: Translate { x: sway }
                DLIcon {
                    anchors.fill: parent
                    name: "snow"
                    tint: index % 3 === 0 ? Theme.highlight : Theme.accentSoft
                }
                NumberAnimation on y {
                    running: iceGroup.visible
                    loops: Animation.Infinite
                    from: -30 - (index % 5) * 60
                    to: root.height + 30
                    duration: 9000 + (index % 6) * 2200
                    easing.type: Easing.Linear
                }
                SequentialAnimation on sway {
                    running: iceGroup.visible
                    loops: Animation.Infinite
                    NumberAnimation { from: -24; to: 24; duration: 3000 + (index % 4) * 600; easing.type: Easing.InOutSine }
                    NumberAnimation { from: 24; to: -24; duration: 3000 + (index % 4) * 600; easing.type: Easing.InOutSine }
                }
                RotationAnimator on rotation {
                    from: 0
                    to: 360
                    duration: 12000 + (index % 5) * 3200
                    loops: Animation.Infinite
                    running: iceGroup.visible
                }
            }
        }
        Repeater {
            model: 4
            Item {
                width: sz
                height: sz
                readonly property int sz: 34 + (index % 2) * 14
                x: ((index * 29 + 18) % 100) / 100 * root.width
                opacity: 0.22
                DLIcon {
                    anchors.fill: parent
                    name: "snow"
                    tint: Theme.accentSoft
                    rotation: (index * 53) % 90
                }
                NumberAnimation on y {
                    running: iceGroup.visible
                    loops: Animation.Infinite
                    from: -70 - index * 90
                    to: root.height + 70
                    duration: 15000 + index * 2600
                    easing.type: Easing.Linear
                }
            }
        }
        // cristales de escarcha grandes en las esquinas
        Repeater {
            model: 2
            Item {
                width: 150 + index * 70
                height: width
                x: index === 0 ? -width * 0.30 : root.width - width * 0.70
                y: index === 0 ? root.height - height * 0.72 : -height * 0.28
                opacity: 0.11
                DLIcon {
                    anchors.fill: parent
                    name: "snow"
                    tint: Theme.accentSoft
                }
                RotationAnimator on rotation {
                    from: 0
                    to: index === 0 ? 360 : -360
                    duration: 90000
                    loops: Animation.Infinite
                    running: iceGroup.visible
                }
            }
        }
        // niebla fria inferior
        Rectangle {
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.bottom: parent.bottom
            height: Math.round(root.height * 0.26)
            gradient: Gradient {
                GradientStop { position: 0.0; color: "transparent" }
                GradientStop { position: 1.0; color: Theme.alpha(Theme.accentSoft, 0.09) }
            }
        }
    }

    // ======================================================== DYNAMO: cosmos y orbitas
    Item {
        id: cosmosGroup
        anchors.fill: parent
        visible: root.active && Theme.effect === "cosmos"
        Repeater {
            model: 22
            Rectangle {
                width: 2 + (index % 3)
                height: width
                radius: width / 2
                color: index % 3 === 0 ? Theme.gold : Theme.accentSoft
                x: ((index * 61 + 17) % 100) / 100 * root.width
                y: ((index * 43 + 7) % 100) / 100 * root.height
                property real twinkle: 0.2
                opacity: twinkle
                SequentialAnimation on twinkle {
                    running: cosmosGroup.visible
                    loops: Animation.Infinite
                    PauseAnimation { duration: index * 240 }
                    NumberAnimation { from: 0.1; to: 0.8; duration: 1400 + (index % 4) * 400; easing.type: Easing.InOutSine }
                    NumberAnimation { from: 0.8; to: 0.1; duration: 1400 + (index % 4) * 400; easing.type: Easing.InOutSine }
                }
            }
        }
        Repeater {
            model: 2
            Item {
                width: 240 + index * 170
                height: width
                x: root.width * 0.70 - width / 2
                y: root.height * 0.52 - height / 2
                RotationAnimator on rotation {
                    from: 0
                    to: index === 0 ? 360 : -360
                    duration: 26000 + index * 16000
                    loops: Animation.Infinite
                    running: cosmosGroup.visible
                }
                Rectangle {
                    anchors.fill: parent
                    radius: width / 2
                    color: "transparent"
                    border.width: 1
                    border.color: Theme.alpha(index === 0 ? Theme.accentSoft : Theme.gold, index === 0 ? 0.16 : 0.10)
                }
                Rectangle {
                    width: 7
                    height: 7
                    radius: 3.5
                    color: index === 0 ? Theme.accentSoft : Theme.gold
                    anchors.horizontalCenter: parent.horizontalCenter
                    y: 0
                    opacity: 0.75
                }
            }
        }
    }

    // ======================================================== IVY: hojas y luciernagas
    Item {
        id: leavesGroup
        anchors.fill: parent
        visible: root.active && Theme.effect === "leaves"
        Repeater {
            model: 10
            Item {
                width: sz
                height: sz
                readonly property int sz: 13 + (index % 3) * 4
                x: ((index * 49 + 11) % 100) / 100 * root.width
                property real sway: 0
                opacity: 0.42
                transform: Translate { x: sway }
                DLIcon {
                    anchors.fill: parent
                    name: "leaf"
                    tint: index % 2 === 0 ? Theme.accentSoft : Theme.gold
                }
                NumberAnimation on y {
                    running: leavesGroup.visible
                    loops: Animation.Infinite
                    from: -30 - (index % 4) * 50
                    to: root.height + 30
                    duration: 9500 + (index % 5) * 2200
                    easing.type: Easing.Linear
                }
                SequentialAnimation on sway {
                    running: leavesGroup.visible
                    loops: Animation.Infinite
                    NumberAnimation { from: -28; to: 28; duration: 3400 + (index % 3) * 700; easing.type: Easing.InOutSine }
                    NumberAnimation { from: 28; to: -28; duration: 3400 + (index % 3) * 700; easing.type: Easing.InOutSine }
                }
                RotationAnimator on rotation {
                    from: -30
                    to: 330
                    duration: 14000 + (index % 4) * 3200
                    loops: Animation.Infinite
                    running: leavesGroup.visible
                }
            }
        }
        Repeater {
            model: 8
            Rectangle {
                width: 4
                height: 4
                radius: 2
                color: Theme.gold
                x: ((index * 67 + 21) % 100) / 100 * root.width
                y: ((index * 29 + 33) % 100) / 100 * root.height
                property real glow: 0.1
                opacity: glow
                SequentialAnimation on glow {
                    running: leavesGroup.visible
                    loops: Animation.Infinite
                    PauseAnimation { duration: index * 420 }
                    NumberAnimation { from: 0.1; to: 0.8; duration: 1600; easing.type: Easing.InOutSine }
                    NumberAnimation { from: 0.8; to: 0.1; duration: 1600; easing.type: Easing.InOutSine }
                }
            }
        }
    }

    // ======================================================== LADY GEIST: espectros y niebla
    Item {
        id: wispsGroup
        anchors.fill: parent
        visible: root.active && Theme.effect === "wisps"
        Repeater {
            model: 10
            Item {
                width: 30
                height: 30
                x: ((index * 53 + 17) % 100) / 100 * root.width
                property real drift: 0
                property real halo: 0
                opacity: halo
                transform: Translate { x: 0; y: drift }
                Rectangle {
                    anchors.centerIn: parent
                    width: 30
                    height: 30
                    radius: 15
                    color: Theme.alpha(index % 2 === 0 ? Theme.accent : Theme.gold, 0.12)
                }
                Rectangle {
                    anchors.centerIn: parent
                    width: 5
                    height: 5
                    radius: 2.5
                    color: index % 2 === 0 ? Theme.accentSoft : Theme.gold
                }
                SequentialAnimation on halo {
                    running: wispsGroup.visible
                    loops: Animation.Infinite
                    PauseAnimation { duration: index * 520 }
                    NumberAnimation { from: 0; to: 0.85; duration: 900; easing.type: Easing.OutCubic }
                    NumberAnimation { from: 0.85; to: 0; duration: 3900; easing.type: Easing.InCubic }
                }
                SequentialAnimation on drift {
                    running: wispsGroup.visible
                    loops: Animation.Infinite
                    PauseAnimation { duration: index * 520 }
                    NumberAnimation { from: root.height * 0.42; to: -root.height * 0.30; duration: 6400; easing.type: Easing.OutCubic }
                }
            }
        }
        Repeater {
            model: 5
            Rectangle {
                width: 220 + index * 50
                height: Math.round(width * 0.42)
                radius: width / 2
                color: index % 2 === 0 ? Theme.alpha(Theme.accent, 0.045) : Theme.alpha(Theme.gold, 0.045)
                x: ((index * 71 + 3) % 100) / 100 * root.width - width / 2
                y: root.height * (0.55 + (index % 3) * 0.12)
                property real mist: 0
                transform: Translate { x: mist; y: 0 }
                SequentialAnimation on mist {
                    running: wispsGroup.visible
                    loops: Animation.Infinite
                    NumberAnimation { from: -50; to: 50; duration: 13000 + index * 1800; easing.type: Easing.InOutSine }
                    NumberAnimation { from: 50; to: -50; duration: 13000 + index * 1800; easing.type: Easing.InOutSine }
                }
            }
        }
    }

    // ======================================================== HOLLIDAY: polvo y chispas
    Item {
        id: dustGroup
        anchors.fill: parent
        visible: root.active && Theme.effect === "dust"
        Repeater {
            model: 18
            Rectangle {
                id: dustMote
                width: 26 + (index % 4) * 12
                height: 2
                radius: 1
                color: index % 2 === 0 ? Theme.accentSoft : Theme.gold
                y: root.height * (0.42 + ((index * 19) % 55) / 100)
                opacity: 0
                transform: Translate { id: dustShift }
                ParallelAnimation {
                    running: dustGroup.visible
                    loops: Animation.Infinite
                    PauseAnimation { duration: index * 420 }
                    NumberAnimation { target: dustShift; property: "x"; from: -60; to: root.width + 80; duration: 5200 + (index % 4) * 1200; easing.type: Easing.Linear }
                    NumberAnimation { target: dustShift; property: "y"; from: 20; to: -30; duration: 5200 + (index % 4) * 1200; easing.type: Easing.Linear }
                    SequentialAnimation {
                        NumberAnimation { target: dustMote; property: "opacity"; from: 0; to: 0.52; duration: 900 }
                        NumberAnimation { target: dustMote; property: "opacity"; from: 0.52; to: 0; duration: 2500 }
                    }
                }
            }
        }
        Repeater {
            model: 7
            Rectangle {
                width: 3 + (index % 2)
                height: width
                radius: width / 2
                color: Theme.gold
                x: ((index * 59 + 23) % 100) / 100 * root.width
                property real spark: 0
                opacity: spark
                SequentialAnimation on spark {
                    running: dustGroup.visible
                    loops: Animation.Infinite
                    PauseAnimation { duration: index * 600 }
                    NumberAnimation { from: 0; to: 0.7; duration: 500 }
                    NumberAnimation { from: 0.7; to: 0; duration: 1700 }
                }
                NumberAnimation on y {
                    running: dustGroup.visible
                    loops: Animation.Infinite
                    from: root.height * 0.9
                    to: root.height * 0.38
                    duration: 4200 + (index % 4) * 900
                    easing.type: Easing.OutCubic
                }
            }
        }
        // luz de atardecer en el horizonte
        Rectangle {
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.bottom: parent.bottom
            height: Math.round(root.height * 0.22)
            gradient: Gradient {
                GradientStop { position: 0.0; color: "transparent" }
                GradientStop { position: 1.0; color: Theme.alpha(Theme.accent, 0.10) }
            }
        }
    }

    // ======================================================== BEBOP: chispas de acero
    Item {
        id: sparkGroup
        anchors.fill: parent
        visible: root.active && Theme.effect === "spark"
        Repeater {
            model: 16
            Rectangle {
                width: 3 + (index % 3) * 2
                height: width
                radius: width / 2
                color: index % 2 === 0 ? Theme.accentSoft : Theme.gold
                x: ((index * 53 + 17) % 100) / 100 * root.width
                property real glow: 0
                property real rise: 0
                opacity: glow
                transform: Translate { y: rise }
                SequentialAnimation on glow {
                    running: sparkGroup.visible
                    loops: Animation.Infinite
                    PauseAnimation { duration: index * 480 }
                    NumberAnimation { from: 0; to: 0.85; duration: 260; easing.type: Easing.OutCubic }
                    NumberAnimation { from: 0.85; to: 0; duration: 1500; easing.type: Easing.InCubic }
                }
                SequentialAnimation on rise {
                    running: sparkGroup.visible
                    loops: Animation.Infinite
                    PauseAnimation { duration: index * 480 }
                    NumberAnimation { from: 40; to: -150; duration: 1800; easing.type: Easing.OutCubic }
                    PauseAnimation { duration: 1400 }
                }
                NumberAnimation on y {
                    running: sparkGroup.visible
                    loops: Animation.Infinite
                    from: root.height * (0.35 + ((index * 29) % 55) / 100)
                    to: root.height * (0.15 + ((index * 29) % 55) / 100)
                    duration: 5200 + (index % 4) * 900
                    easing.type: Easing.InOutSine
                }
            }
        }
        Repeater {
            model: 3
            Rectangle {
                id: sparkStreak
                width: 90
                height: 2
                radius: 1
                color: Theme.alpha(Theme.accent, 0.5)
                y: root.height * (0.2 + index * 0.28)
                opacity: 0
                transform: Translate { id: sparkStreakShift }
                ParallelAnimation {
                    running: sparkGroup.visible
                    loops: Animation.Infinite
                    PauseAnimation { duration: index * 1900 }
                    NumberAnimation { target: sparkStreakShift; property: "x"; from: -120; to: root.width + 120; duration: 1900; easing.type: Easing.OutCubic }
                    SequentialAnimation {
                        NumberAnimation { target: sparkStreak; property: "opacity"; from: 0; to: 0.65; duration: 140 }
                        NumberAnimation { target: sparkStreak; property: "opacity"; to: 0; duration: 900 }
                    }
                }
            }
        }
    }

    // ======================================================== CALICO: estrellas de neon
    Item {
        id: starsGroup
        anchors.fill: parent
        visible: root.active && Theme.effect === "stars"
        Repeater {
            model: 14
            Item {
                width: sz
                height: sz
                readonly property int sz: 9 + (index % 4) * 3
                x: ((index * 61 + 13) % 100) / 100 * root.width
                y: ((index * 43 + 9) % 100) / 100 * root.height
                property real twinkle: 0.15
                opacity: twinkle
                DLIcon {
                    anchors.fill: parent
                    name: "stars"
                    tint: index % 3 === 0 ? Theme.gold : Theme.accent
                }
                SequentialAnimation on twinkle {
                    running: starsGroup.visible
                    loops: Animation.Infinite
                    PauseAnimation { duration: index * 380 }
                    NumberAnimation { from: 0.12; to: 0.8; duration: 1500 + (index % 4) * 420; easing.type: Easing.InOutSine }
                    NumberAnimation { from: 0.8; to: 0.12; duration: 1500 + (index % 4) * 420; easing.type: Easing.InOutSine }
                }
            }
        }
        Repeater {
            model: 5
            Rectangle {
                width: 5 + (index % 2) * 3
                height: width
                radius: width / 2
                color: Theme.accentSoft
                x: ((index * 47 + 31) % 100) / 100 * root.width
                property real rise: 0
                opacity: 0
                transform: Translate { y: rise }
                SequentialAnimation on opacity {
                    running: starsGroup.visible
                    loops: Animation.Infinite
                    PauseAnimation { duration: index * 1100 }
                    NumberAnimation { from: 0; to: 0.6; duration: 900; easing.type: Easing.OutCubic }
                    NumberAnimation { from: 0.6; to: 0; duration: 2400; easing.type: Easing.InCubic }
                }
                SequentialAnimation on rise {
                    running: starsGroup.visible
                    loops: Animation.Infinite
                    PauseAnimation { duration: index * 1100 }
                    NumberAnimation { from: 60; to: -180; duration: 3300; easing.type: Easing.OutCubic }
                    PauseAnimation { duration: 900 }
                }
                NumberAnimation on y {
                    running: starsGroup.visible
                    loops: Animation.Infinite
                    from: root.height * 0.8
                    to: root.height * 0.55
                    duration: 6400 + (index % 3) * 1000
                    easing.type: Easing.InOutSine
                }
            }
        }
    }

    // ======================================================== HIDDEN KING: oro, brasas y rayos
    Item {
        id: goldGroup
        anchors.fill: parent
        visible: root.active && Theme.effect === "gold"
        Repeater {
            model: 3
            Rectangle {
                width: 2
                height: root.height * 1.2
                color: Theme.alpha(Theme.gold, 0.10)
                rotation: -24 + index * 24
                x: root.width * (0.18 + index * 0.32)
                y: -root.height * 0.1
                property real beam: 0.4
                opacity: beam
                SequentialAnimation on beam {
                    running: goldGroup.visible
                    loops: Animation.Infinite
                    PauseAnimation { duration: index * 900 }
                    NumberAnimation { from: 0.22; to: 0.75; duration: 3800; easing.type: Easing.InOutSine }
                    NumberAnimation { from: 0.75; to: 0.22; duration: 3800; easing.type: Easing.InOutSine }
                }
            }
        }
        Repeater {
            model: 24
            Rectangle {
                width: 2 + (index % 3) * 1.5
                height: width
                radius: width / 2
                color: index % 3 === 0 ? Theme.highlight : Theme.gold
                x: ((index * 67 + 19) % 100) / 100 * root.width
                property real ember: 0
                opacity: ember
                SequentialAnimation on ember {
                    running: goldGroup.visible
                    loops: Animation.Infinite
                    PauseAnimation { duration: index * 240 }
                    NumberAnimation { from: 0; to: 0.85; duration: 700; easing.type: Easing.OutCubic }
                    NumberAnimation { from: 0.85; to: 0; duration: 2600; easing.type: Easing.InCubic }
                }
                NumberAnimation on y {
                    running: goldGroup.visible
                    loops: Animation.Infinite
                    from: root.height * 0.98
                    to: root.height * (0.10 + (index % 4) * 0.10)
                    duration: 5600 + (index % 5) * 1100
                    easing.type: Easing.OutCubic
                }
            }
        }
        Repeater {
            model: 7
            Item {
                width: sz
                height: sz
                readonly property int sz: 22 + (index % 3) * 10
                x: ((index * 71 + 9) % 100) / 100 * root.width
                y: root.height * (0.18 + ((index * 23) % 60) / 100)
                property real glow: 0.2
                opacity: glow
                DLIcon {
                    anchors.fill: parent
                    name: "diamond"
                    tint: Theme.gold
                }
                SequentialAnimation on glow {
                    running: goldGroup.visible
                    loops: Animation.Infinite
                    PauseAnimation { duration: index * 700 }
                    NumberAnimation { from: 0.08; to: 0.5; duration: 2400; easing.type: Easing.InOutSine }
                    NumberAnimation { from: 0.5; to: 0.08; duration: 2400; easing.type: Easing.InOutSine }
                }
            }
        }
        Rectangle {
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.bottom: parent.bottom
            height: Math.round(root.height * 0.32)
            gradient: Gradient {
                GradientStop { position: 0.0; color: "transparent" }
                GradientStop { position: 1.0; color: Theme.alpha(Theme.accent, 0.12) }
            }
            SequentialAnimation on opacity {
                running: goldGroup.visible
                loops: Animation.Infinite
                NumberAnimation { from: 0.5; to: 1.0; duration: 2400; easing.type: Easing.InOutSine }
                NumberAnimation { from: 1.0; to: 0.5; duration: 2400; easing.type: Easing.InOutSine }
            }
        }
    }

    // ======================================================== ARCHMOTHER: zafiros y ondas
    Item {
        id: sapphireGroup
        anchors.fill: parent
        visible: root.active && Theme.effect === "sapphire"
        Repeater {
            model: 3
            Rectangle {
                width: 260 + index * 190
                height: width
                radius: width / 2
                color: "transparent"
                border.width: 1
                border.color: Theme.alpha(Theme.accentSoft, 0.14)
                x: root.width * 0.72 - width / 2
                y: root.height * 0.52 - height / 2
                property real ripple: 0.3
                opacity: ripple
                SequentialAnimation on ripple {
                    running: sapphireGroup.visible
                    loops: Animation.Infinite
                    PauseAnimation { duration: index * 2300 }
                    NumberAnimation { from: 0.08; to: 0.62; duration: 2600; easing.type: Easing.OutCubic }
                    NumberAnimation { from: 0.62; to: 0.08; duration: 3600; easing.type: Easing.InOutSine }
                }
            }
        }
        Repeater {
            model: 16
            Item {
                width: sz
                height: sz
                readonly property int sz: 11 + (index % 4) * 4
                x: ((index * 59 + 13) % 100) / 100 * root.width
                property real drift: 0
                property real glow: 0.25
                opacity: glow
                transform: Translate { y: drift }
                DLIcon {
                    anchors.fill: parent
                    name: index % 2 === 0 ? "diamond" : "soul"
                    tint: index % 3 === 0 ? Theme.highlight : Theme.accentSoft
                    rotation: (index * 37) % 90
                }
                SequentialAnimation on glow {
                    running: sapphireGroup.visible
                    loops: Animation.Infinite
                    PauseAnimation { duration: index * 380 }
                    NumberAnimation { from: 0.10; to: 0.62; duration: 2100; easing.type: Easing.InOutSine }
                    NumberAnimation { from: 0.62; to: 0.10; duration: 2600; easing.type: Easing.InOutSine }
                }
                NumberAnimation on drift {
                    running: sapphireGroup.visible
                    loops: Animation.Infinite
                    from: 60 + (index % 4) * 30
                    to: -120 - (index % 3) * 50
                    duration: 12000 + (index % 5) * 2400
                    easing.type: Easing.InOutSine
                }
            }
        }
        Rectangle {
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.bottom: parent.bottom
            height: Math.round(root.height * 0.34)
            gradient: Gradient {
                GradientStop { position: 0.0; color: "transparent" }
                GradientStop { position: 1.0; color: Theme.alpha(Theme.accent, 0.13) }
            }
            SequentialAnimation on opacity {
                running: sapphireGroup.visible
                loops: Animation.Infinite
                NumberAnimation { from: 0.55; to: 1.0; duration: 2600; easing.type: Easing.InOutSine }
                NumberAnimation { from: 1.0; to: 0.55; duration: 2600; easing.type: Easing.InOutSine }
            }
        }
    }
}
