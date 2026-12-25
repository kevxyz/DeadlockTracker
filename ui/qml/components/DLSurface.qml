import QtQuick
import "../theme"

// Superficie moderna: rectangulo con radio pequeno, borde fino y linea de acento opcional.
// Sustituye al marco angular en tarjetas, paneles, botones y campos.
Rectangle {
    id: root
    property color fillTop: Theme.panel
    property color fillBottom: Theme.panelDeep
    property color line: Theme.alpha(Theme.text, 0.10)
    property color accent: Theme.accent
    property real corner: Theme.radius
    property bool highlighted: false
    property bool showAccent: true

    radius: root.corner
    color: "transparent"
    border.width: 1
    border.color: root.highlighted ? Theme.alpha(root.accent, 0.72) : root.line
    Behavior on border.color {
        enabled: Theme.motion
        ColorAnimation { duration: Theme.durHover; easing.type: Easing.OutCubic }
    }
    Behavior on fillTop {
        enabled: Theme.motion
        ColorAnimation { duration: Theme.durHover; easing.type: Easing.OutCubic }
    }
    Behavior on fillBottom {
        enabled: Theme.motion
        ColorAnimation { duration: Theme.durHover; easing.type: Easing.OutCubic }
    }
    Behavior on accent {
        enabled: Theme.motion
        ColorAnimation { duration: Theme.durHover; easing.type: Easing.OutCubic }
    }
    gradient: Gradient {
        GradientStop { position: 0.0; color: root.fillTop }
        GradientStop { position: 1.0; color: root.fillBottom }
    }

    // barra de acento superior izquierda
    Rectangle {
        visible: root.showAccent
        x: 14; y: 0
        width: 26; height: 2
        radius: 1
        color: root.highlighted ? Theme.highlight : root.accent
    }
}
