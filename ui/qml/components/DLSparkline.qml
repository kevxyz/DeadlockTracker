import QtQuick
import QtQuick.Shapes
import "../theme"

// Grafico de linea/area con QtQuick.Shapes: rejilla, area degradada y tooltip.
Item {
    id: root
    property var points: []              // [{x, y}]
    property color lineColor: Theme.accent
    property bool area: true
    property bool showGrid: true
    property int decimals: 1
    property string suffix: ""
    property real fixedMin: NaN
    property real fixedMax: NaN
    property string labelStart: ""
    property string labelEnd: ""
    property int padL: 46
    property int padR: 10
    property int padT: 12
    property int padB: 22

    property var _line: []
    property var _areaPts: []
    property real _minY: 0
    property real _maxY: 1
    property int _hoverIndex: -1
    property real _reveal: 1

    readonly property bool hasData: _line.length > 1

    function formatValue(v) {
        if (suffix === "%") return v.toFixed(decimals) + "%"
        var abs = Math.abs(v)
        if (abs >= 1000) return (v / 1000).toFixed(1) + "k"
        return v.toFixed(decimals)
    }

    function recompute() {
        var pts = root.points || []
        if (pts.length < 2 || root.width <= 0 || root.height <= 0) {
            root._line = []
            root._areaPts = []
            root._hoverIndex = -1
            return
        }
        var plotW = root.width - root.padL - root.padR
        var plotH = root.height - root.padT - root.padB
        if (plotW <= 4 || plotH <= 4) return
        var minX = pts[0].x, maxX = pts[0].x, minY = pts[0].y, maxY = pts[0].y
        for (var i = 1; i < pts.length; i++) {
            if (pts[i].x < minX) minX = pts[i].x
            if (pts[i].x > maxX) maxX = pts[i].x
            if (pts[i].y < minY) minY = pts[i].y
            if (pts[i].y > maxY) maxY = pts[i].y
        }
        if (!isNaN(root.fixedMin)) minY = root.fixedMin
        if (!isNaN(root.fixedMax)) maxY = root.fixedMax
        if (maxY - minY < 1e-9) { maxY += 1; minY = Math.max(0, minY - 1) }
        if (isNaN(root.fixedMax)) {
            var pad = (maxY - minY) * 0.12
            maxY += pad
            minY = Math.max(0, minY - pad)
        }
        if (maxX === minX) maxX = minX + 1
        root._minY = minY
        root._maxY = maxY
        var line = []
        var baseY = root.padT + plotH
        for (var j = 0; j < pts.length; j++) {
            var px = root.padL + (pts[j].x - minX) / (maxX - minX) * plotW
            var py = root.padT + (1 - (pts[j].y - minY) / (maxY - minY)) * plotH
            line.push(Qt.point(px, py))
        }
        var areaPts = [Qt.point(line[0].x, baseY)]
        for (var k = 0; k < line.length; k++) areaPts.push(line[k])
        areaPts.push(Qt.point(line[line.length - 1].x, baseY))
        root._line = line
        root._areaPts = areaPts
        root._hoverIndex = -1
    }

    // el trazo se dibuja de izquierda a derecha (con reduccion de movimiento aparece completo)
    function reveal() {
        if (Theme.motion) {
            root._reveal = 0
            revealAnim.restart()
        } else {
            root._reveal = 1
        }
    }
    NumberAnimation {
        id: revealAnim
        target: root
        property: "_reveal"
        from: 0
        to: 1
        duration: Theme.durReveal
        easing.type: Easing.OutCubic
    }

    function updateHover(mx, my) {
        if (!root.hasData) return
        if (mx < root.padL - 12 || mx > root.width - root.padR + 12) { root._hoverIndex = -1; return }
        var best = 0
        var bestDist = 1e9
        for (var i = 0; i < root._line.length; i++) {
            var d = Math.abs(root._line[i].x - mx)
            if (d < bestDist) { bestDist = d; best = i }
        }
        root._hoverIndex = best
    }

    onPointsChanged: { Qt.callLater(recompute); Qt.callLater(reveal) }
    onWidthChanged: Qt.callLater(recompute)
    onHeightChanged: Qt.callLater(recompute)
    Component.onCompleted: { recompute(); reveal() }

    // rejilla
    Rectangle { visible: root.showGrid && root.hasData; x: root.padL; y: root.padT; width: parent.width - root.padL - root.padR; height: 1; color: Theme.alpha(Theme.text, 0.14) }
    Rectangle { visible: root.showGrid && root.hasData; x: root.padL; y: root.padT + (parent.height - root.padT - root.padB) / 2; width: parent.width - root.padL - root.padR; height: 1; color: Theme.alpha(Theme.text, 0.07) }
    Rectangle { visible: root.showGrid && root.hasData; x: root.padL; y: parent.height - root.padB; width: parent.width - root.padL - root.padR; height: 1; color: Theme.alpha(Theme.text, 0.26) }

    // trazo y area (Shape a tamano final)
    Item {
        x: 0; y: 0
        height: root.height
        width: Math.max(1, Math.round(root.width * root._reveal))
        clip: true
        Shape {
            x: 0; y: 0
            width: root.width
            height: root.height
            visible: root.hasData
            ShapePath {
                fillColor: root.area ? Theme.alpha(root.lineColor, 0.20) : "transparent"
                strokeColor: "transparent"
                PathPolyline { path: root._areaPts }
            }
            ShapePath {
                fillColor: "transparent"
                strokeColor: root.lineColor
                strokeWidth: 2.4
                capStyle: ShapePath.RoundCap
                joinStyle: ShapePath.RoundJoin
                PathPolyline { path: root._line }
            }
        }
    }

    // etiquetas de eje Y
    Text {
        visible: root.hasData
        x: 0; y: root.padT - 7
        width: root.padL - 8
        horizontalAlignment: Text.AlignRight
        text: root.formatValue(root._maxY)
        color: Theme.textDim
        font.family: Theme.fNum
        font.pixelSize: 13
    }
    Text {
        visible: root.hasData
        x: 0; y: root.height - root.padB - 6
        width: root.padL - 8
        horizontalAlignment: Text.AlignRight
        text: root.formatValue(root._minY)
        color: Theme.textDim
        font.family: Theme.fNum
        font.pixelSize: 13
    }
    Text {
        visible: root.hasData && root.labelStart !== ""
        x: root.padL; y: root.height - 15
        text: root.labelStart
        color: Theme.textMute
        font.family: Theme.fBody
        font.pixelSize: 12
    }
    Text {
        visible: root.hasData && root.labelEnd !== ""
        x: root.width - root.padR - width; y: root.height - 15
        text: root.labelEnd
        color: Theme.textMute
        font.family: Theme.fBody
        font.pixelSize: 12
    }

    // tooltip
    readonly property bool _tipVisible: hasData && _hoverPt !== null && _reveal > 0.98
    readonly property var _hoverPt: (_hoverIndex >= 0 && _hoverIndex < _line.length) ? _line[_hoverIndex] : null

    Rectangle {
        visible: root._tipVisible
        x: root._hoverPt ? root._hoverPt.x : 0
        y: root.padT
        width: 1
        height: root.height - root.padT - root.padB
        color: Theme.alpha(Theme.highlight, 0.35)
    }
    Rectangle {
        visible: root._tipVisible
        width: 8; height: 8; rotation: 45
        x: (root._hoverPt ? root._hoverPt.x : 0) - 4
        y: (root._hoverPt ? root._hoverPt.y : 0) - 4
        color: Theme.highlight
    }
    Rectangle {
        id: tip
        visible: root._tipVisible
        width: tipText.implicitWidth + 16
        height: 24
        color: Theme.panelDeep
        border.color: Theme.accent
        border.width: 1
        x: root._hoverPt
           ? Math.max(root.padL, Math.min(root._hoverPt.x - width / 2, root.width - root.padR - width)) : 0
        y: root._hoverPt ? Math.max(2, root._hoverPt.y - 32) : 0
        Text {
            id: tipText
            anchors.centerIn: parent
            text: (root._hoverIndex >= 0 && root._hoverIndex < root.points.length)
                  ? root.formatValue(root.points[root._hoverIndex].y) : ""
            color: Theme.highlight
            font.family: Theme.fNum
            font.pixelSize: 13
            font.weight: Font.DemiBold
        }
    }

    MouseArea {
        anchors.fill: parent
        hoverEnabled: true
        acceptedButtons: Qt.NoButton
        onPositionChanged: (mouse) => root.updateHover(mouse.x, mouse.y)
        onExited: root._hoverIndex = -1
    }
}
