import QtQuick
import QtQuick.Shapes
import "../theme"

// Marco angular con dos esquinas cortadas a 45 grados, relleno degradado y hairline.
// Base comun de tarjetas, paneles, botones y campos (sin texturas genericas).
Item {
    id: root
    property color fillTop: Theme.panel
    property color fillBottom: Theme.panelDeep
    property color line: Theme.alpha(Theme.text, 0.10)
    property color accent: Theme.accent
    property real cut: 18
    property bool highlighted: false
    property bool showAccent: true

    readonly property var _pts: [
        Qt.point(0.5, 0.5),
        Qt.point(Math.max(1, width - cut), 0.5),
        Qt.point(width - 0.5, cut + 0.5),
        Qt.point(width - 0.5, height - 0.5),
        Qt.point(cut, height - 0.5),
        Qt.point(0.5, height - cut - 0.5)
    ]

    Shape {
        anchors.fill: parent
        visible: root.width > 2 && root.height > 2
        ShapePath {
            fillGradient: LinearGradient {
                x1: 0
                y1: 0
                x2: 0
                y2: root.height
                GradientStop { position: 0.0; color: root.fillTop }
                GradientStop { position: 1.0; color: root.fillBottom }
            }
            strokeColor: root.highlighted ? Theme.alpha(root.accent, 0.85) : root.line
            strokeWidth: 1
            PathPolyline { path: root._pts }
        }
    }

    // escuadra de acento arriba a la izquierda
    Rectangle {
        visible: root.showAccent
        x: 0; y: 0
        width: 26; height: 2
        color: root.highlighted ? Theme.highlight : root.accent
    }
    Rectangle {
        visible: root.showAccent
        x: 0; y: 0
        width: 2; height: 14
        color: root.accent
        opacity: 0.55
    }
}
