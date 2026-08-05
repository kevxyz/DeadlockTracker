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
