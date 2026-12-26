import QtQuick
import QtQuick.Shapes
import "../theme"

// Fondo vivo del tema: degradado y resplandores vectoriales, retrato grande del heroe,
// efectos animados propios de cada heroe (nieve, cartas, fuego, petalos, tormenta...),
// vineta radial vectorial y grano. Se apaga con Modo rendimiento y se pausa al minimizar.
Item {
    id: root
    property real ambient: 0     // respiracion lenta de luces y retrato

    SequentialAnimation on ambient {
        running: Theme.effects && Theme.motion && !Theme.suspended && root.visible
        loops: Animation.Infinite
        NumberAnimation { from: 0.0; to: 1.0; duration: 6000; easing.type: Easing.InOutSine }
        NumberAnimation { from: 1.0; to: 0.0; duration: 6000; easing.type: Easing.InOutSine }
    }

    // base: degradado vertical del tema (vectorial, sin texturas estiradas)
    Rectangle {
        anchors.fill: parent
        gradient: Gradient {
            orientation: Gradient.Vertical
            GradientStop { position: 0.0; color: Theme.bg1 }
            GradientStop { position: 0.42; color: Theme.bg0 }
            GradientStop { position: 1.0; color: Theme.bg0 }
        }
    }

    // imagen de fondo propia del tema personalizado (cubre toda la ventana)
    Image {
        id: customBg
        anchors.fill: parent
        source: Theme.customBackground
        fillMode: Image.PreserveAspectCrop
        asynchronous: true
        cache: true
        smooth: true
        visible: source !== "" && status === Image.Ready
        opacity: 0.5
    }
    Rectangle {
        anchors.fill: parent
        visible: customBg.visible
        color: Theme.alpha(Theme.bg0, 0.34)
    }

    // resplandor principal (arriba a la derecha)
    Shape {
        id: glowTop
        anchors.fill: parent
        visible: Theme.effects
        transform: Translate { id: glowTopShift }
        ShapePath {
            strokeColor: "transparent"
            fillGradient: RadialGradient {
                centerX: root.width * 0.76
                centerY: root.height * 0.06
                centerRadius: Math.max(root.width, root.height) * 0.60
                focalX: centerX
                focalY: centerY
                GradientStop { position: 0.0; color: Theme.alpha(Theme.accent, 0.22 + 0.08 * root.ambient) }
                GradientStop { position: 0.36; color: Theme.alpha(Theme.accentDeep, 0.18 + 0.05 * root.ambient) }
                GradientStop { position: 0.72; color: Theme.alpha(Theme.accentDeep, 0.06) }
                GradientStop { position: 1.0; color: "transparent" }
            }
            startX: -2
            startY: -2
            PathPolyline {
                path: [
                    Qt.point(0, 0),
                    Qt.point(root.width + 4, 0),
                    Qt.point(root.width + 4, root.height + 4),
                    Qt.point(0, root.height + 4)
                ]
            }
        }
    }
    SequentialAnimation {
        running: Theme.effects && Theme.motion && !Theme.suspended && root.visible
        loops: Animation.Infinite
        NumberAnimation { target: glowTopShift; property: "x"; from: -26; to: 26; duration: 9000; easing.type: Easing.InOutSine }
        NumberAnimation { target: glowTopShift; property: "x"; from: 26; to: -26; duration: 9000; easing.type: Easing.InOutSine }
    }

    // resplandor secundario (abajo a la izquierda)
    Shape {
        id: glowBottom
        anchors.fill: parent
        visible: Theme.effects
        transform: Translate { id: glowBottomShift }
        ShapePath {
            strokeColor: "transparent"
            fillGradient: RadialGradient {
                centerX: root.width * 0.10
                centerY: root.height * 0.98
                centerRadius: Math.max(root.width, root.height) * 0.52
                focalX: centerX
                focalY: centerY
                GradientStop { position: 0.0; color: Theme.alpha(Theme.gold, 0.13 + 0.05 * root.ambient) }
                GradientStop { position: 0.48; color: Theme.alpha(Theme.gold, 0.04) }
                GradientStop { position: 1.0; color: "transparent" }
            }
            startX: -2
            startY: -2
            PathPolyline {
                path: [
                    Qt.point(0, 0),
                    Qt.point(root.width + 4, 0),
                    Qt.point(root.width + 4, root.height + 4),
                    Qt.point(0, root.height + 4)
                ]
            }
        }
    }
    SequentialAnimation {
        running: Theme.effects && Theme.motion && !Theme.suspended && root.visible
        loops: Animation.Infinite
        NumberAnimation { target: glowBottomShift; property: "y"; from: 18; to: -18; duration: 11000; easing.type: Easing.InOutSine }
        NumberAnimation { target: glowBottomShift; property: "y"; from: -18; to: 18; duration: 11000; easing.type: Easing.InOutSine }
    }

    // retrato grande del heroe del tema, a la derecha (nativo 480 px, sin estirar)
    Image {
        id: heroArt
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        anchors.rightMargin: Math.round(root.width * 0.012)
        anchors.bottomMargin: -Math.round(root.height * 0.012)
        height: Math.min(Math.round(root.height * 0.86), 480)
        width: Math.round(height * 1.18)
        source: Theme.heroArt
        fillMode: Image.PreserveAspectFit
        horizontalAlignment: Image.AlignRight
        verticalAlignment: Image.AlignBottom
        asynchronous: true
        cache: true
        smooth: true
        visible: Theme.customBackground === "" && source !== "" && status === Image.Ready
        opacity: Theme.effects ? 0.42 + 0.05 * root.ambient : 0.22
        property real floatY: 0
        transform: Translate { y: heroArt.floatY }
        SequentialAnimation on floatY {
            running: Theme.effects && Theme.motion && !Theme.suspended && root.visible && heroArt.visible
            loops: Animation.Infinite
            NumberAnimation { from: -7; to: 7; duration: 4200; easing.type: Easing.InOutSine }
            NumberAnimation { from: 7; to: -7; duration: 4200; easing.type: Easing.InOutSine }
        }
    }

    // oscurecido inferior para que las tarjetas y el pie se lean bien
    Rectangle {
        anchors.fill: parent
        visible: Theme.effects
        gradient: Gradient {
            GradientStop { position: 0.0; color: "transparent" }
            GradientStop { position: 0.70; color: "transparent" }
            GradientStop { position: 1.0; color: Theme.alpha(Theme.bg0, 0.72) }
        }
    }

    // efectos animados propios del heroe
    DLBackdropFx { anchors.fill: parent }

    // vineta radial vectorial (sin imagen estirada)
    Shape {
        anchors.fill: parent
        visible: Theme.effects
        ShapePath {
            strokeColor: "transparent"
            fillGradient: RadialGradient {
                centerX: root.width / 2
                centerY: root.height / 2
                centerRadius: Math.max(root.width, root.height) * 0.74
                focalX: centerX
                focalY: centerY
                GradientStop { position: 0.0; color: Qt.rgba(0, 0, 0, 0) }
                GradientStop { position: 0.62; color: Qt.rgba(0, 0, 0, 0) }
                GradientStop { position: 1.0; color: Qt.rgba(0, 0, 0, 0.55) }
            }
            startX: -2
            startY: -2
            PathPolyline {
                path: [
                    Qt.point(0, 0),
                    Qt.point(root.width + 4, 0),
                    Qt.point(root.width + 4, root.height + 4),
                    Qt.point(0, root.height + 4)
                ]
            }
        }
    }

    // grano fino (tesela 128 px, opacidad muy baja)
    Item {
        anchors.fill: parent
        visible: Theme.effects
        Image {
            anchors.fill: parent
            source: Theme.texRoot + "grain.png"
            fillMode: Image.Tile
            opacity: 0.08
            cache: true
        }
    }
}
