import QtQuick
import "../theme"

// Cifra KPI sin tarjeta: etiqueta en versalitas, numero condensado enorme y subtexto.
// Con `animate: true` la cifra hace count-up de 600 ms (OutExpo) una sola vez.
// Con `compact: true` muestra solo icono + etiqueta + cifra (para bandas densas).
Item {
    id: root
    property string label: ""
    property string value: ""
    property real number: NaN
    property int decimals: 0
    property string prefix: ""
    property string suffix: ""
    property string sub: ""
    property string icon: ""
    property color accent: Theme.accent
    property bool animate: false
    property bool pulse: false     // pulso sutil (racha)
    property bool compact: false

    property bool _counting: false
    property real _shown: 0

    readonly property bool numeric: !isNaN(number)
    readonly property string displayText: _counting ? prefix + formatNumber(_shown) + suffix : value

    implicitHeight: compact ? 56 : 112
    implicitWidth: 170

    function formatNumber(v) {
        var fixed = Math.abs(v).toFixed(decimals)
        var parts = fixed.split(".")
        var whole = parts[0]
        var out = ""
        while (whole.length > 3) {
            out = "." + whole.slice(-3) + out
            whole = whole.slice(0, -3)
        }
        out = whole + out
        if (parts.length > 1) out += "." + parts[1]
        return (v < 0 ? "-" : "") + out
    }
    function refresh() {
        if (root.animate && root.numeric && Theme.motion) {
            root._counting = true
            root._shown = 0
            countAnim.to = root.number
            countAnim.restart()
        } else {
            root._counting = false
        }
    }
    onAnimateChanged: Qt.callLater(refresh)
    onNumberChanged: Qt.callLater(refresh)
    Component.onCompleted: refresh()

    NumberAnimation {
        id: countAnim
        target: root
        property: "_shown"
        from: 0
        duration: Theme.durCount
        easing.type: Easing.OutExpo
        onFinished: root._counting = false
    }

    // pulso sutil en la racha activa (se apaga con reduce motion / rendimiento)
    Rectangle {
        visible: root.pulse && Theme.effects && !root.compact
        x: 0; y: 30
        width: 2; height: parent.height - 46
        color: root.accent
        SequentialAnimation on opacity {
            running: root.pulse && Theme.effects && root.visible
            loops: Animation.Infinite
            NumberAnimation { from: 0.15; to: 0.95; duration: 900; easing.type: Easing.InOutQuad }
            NumberAnimation { from: 0.95; to: 0.15; duration: 900; easing.type: Easing.InOutQuad }
        }
    }

    Text {
        x: 0
        y: root.compact ? 4 : 6
        width: parent.width - (root.compact ? 50 : 26)
        text: qsTr(root.label).toUpperCase()
        color: Theme.textDim
        font.family: Theme.fBody
        font.weight: Font.DemiBold
        font.pixelSize: Theme.fsKicker
        font.letterSpacing: root.compact ? 1.4 : 1.8
        elide: Text.ElideRight
    }
    DLIcon {
        visible: root.icon !== ""
        name: root.icon
        size: root.compact ? 17 : 16
        tint: root.accent
        anchors.right: parent.right
        anchors.rightMargin: root.compact ? 12 : 22
        anchors.top: parent.top
        anchors.topMargin: root.compact ? 5 : 6
        opacity: 0.85
    }
    Rectangle {
        visible: !root.compact
        x: 0; y: 26
        width: 18; height: 2
        color: root.accent
        opacity: 0.9
    }
    Text {
        id: valueText
        x: root.compact ? 0 : -1
        y: root.compact ? 21 : 32
        width: parent.width - (root.compact ? 18 : 16)
        height: root.compact ? 34 : 48
        text: root.displayText
        color: Theme.text
        font.family: Theme.fNum
        font.weight: Font.Bold
        font.pixelSize: root.compact ? 26 : 42
        verticalAlignment: Text.AlignVCenter
        elide: Text.ElideRight
    }
    Text {
        visible: !root.compact
        x: 0
        anchors.bottom: parent.bottom
        anchors.bottomMargin: 12
        width: parent.width - 18
        text: root.sub
        color: Theme.textDim
        font.family: Theme.fBody
        font.pixelSize: Theme.fsSmall
        elide: Text.ElideRight
    }
}
