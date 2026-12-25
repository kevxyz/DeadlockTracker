import QtQuick
import "../theme"

// Barras verticales (KDA semanal) con tooltip al pasar el raton.
Item {
    id: root
    property var bars: []                    // [{label, value, hint}]
    property color barColor: Theme.accent
    property int decimals: 2
    property int padL: 36
    property int padR: 6
    property int padT: 14
    property int padB: 22

    property real _max: 1
    property int _hover: -1
    property real _grow: 0
    // Etiqueta cada N barras para que nunca se corten ni se pisen (Radiance es ancha).
    readonly property real _slotW: (width - padL - padR) / Math.max(1, bars.length)
    readonly property int labelStep: Math.max(1, Math.ceil(52 / Math.max(1, _slotW)))

    onBarsChanged: {
        var m = 1
        for (var i = 0; i < bars.length; i++) {
            if (bars[i].value > m) m = bars[i].value
        }
        _max = m * 1.12
        _hover = -1
        if (Theme.motion) {
            _grow = 0
            growAnim.restart()
        } else {
            _grow = 1
        }
    }
    NumberAnimation {
        id: growAnim
        target: root
        property: "_grow"
        from: 0
        to: 1
        duration: Theme.durReveal
        easing.type: Easing.OutCubic
    }

    Rectangle { visible: root.bars.length > 0; x: root.padL; y: root.padT; width: parent.width - root.padL - root.padR; height: 1; color: Theme.alpha(Theme.text, 0.14) }
    Rectangle { visible: root.bars.length > 0; x: root.padL; y: root.padT + (parent.height - root.padT - root.padB) / 2; width: parent.width - root.padL - root.padR; height: 1; color: Theme.alpha(Theme.text, 0.07) }
    Rectangle { visible: root.bars.length > 0; x: root.padL; y: parent.height - root.padB; width: parent.width - root.padL - root.padR; height: 1; color: Theme.alpha(Theme.text, 0.26) }

    Text {
        visible: root.bars.length > 0
        x: 0; y: root.padT - 7
        width: root.padL - 8
        horizontalAlignment: Text.AlignRight
        text: root._max.toFixed(1)
        color: Theme.textDim
        font.family: Theme.fNum
        font.pixelSize: 13
    }
    Text {
        visible: root.bars.length > 0
        x: 0; y: root.height - root.padB - 6
        width: root.padL - 8
        horizontalAlignment: Text.AlignRight
        text: "0"
        color: Theme.textDim
        font.family: Theme.fNum
        font.pixelSize: 13
    }

    Item {
        x: 0; y: 0
        width: root.width
        height: root.height
        Repeater {
            model: root.bars
            Item {
                id: slot
                readonly property real slotW: (root.width - root.padL - root.padR) / Math.max(1, root.bars.length)
                readonly property real plotH: root.height - root.padT - root.padB
                readonly property real barH: Math.max(2 * root._grow, (modelData.value / root._max) * plotH * root._grow)
                readonly property bool hovered: itemMouse.containsMouse
                x: root.padL + index * slotW
                y: root.padT
                width: slotW
                height: plotH

                Rectangle {
                    width: Math.max(4, Math.min(26, slot.slotW * 0.52))
                    height: slot.barH
                    x: (slot.slotW - width) / 2
                    y: slot.plotH - height
                    color: slot.hovered || root._hover === index ? Theme.highlight : Theme.alpha(root.barColor, 0.9)
                    radius: 2
                    transformOrigin: Item.Bottom
                    scale: slot.hovered || root._hover === index ? 1.06 : 1.0
                    Behavior on color {
                        enabled: Theme.motion
                        ColorAnimation { duration: Theme.durFast }
                    }
                    Behavior on scale {
                        enabled: Theme.motion
                        NumberAnimation { duration: Theme.durFast; easing.type: Easing.OutCubic }
                    }
                }
                Text {
                    readonly property real labelW: Math.max(slot.slotW, slot.slotW * root.labelStep)
                    visible: root.bars.length > 0 && index % root.labelStep === 0
                    width: labelW
                    x: Math.max(0, Math.min(slot.x + slot.slotW / 2 - labelW / 2, root.width - labelW)) - slot.x
                    y: slot.plotH + 6
                    horizontalAlignment: Text.AlignHCenter
                    text: modelData.label
                    color: slot.hovered ? Theme.text : Theme.textMute
                    font.family: Theme.fNum
                    font.pixelSize: 12
                    elide: Text.ElideRight
                }
                MouseArea {
                    id: itemMouse
                    anchors.fill: parent
                    hoverEnabled: true
                    acceptedButtons: Qt.NoButton
                    onEntered: root._hover = index
                    onExited: if (root._hover === index) root._hover = -1
                }
            }
        }
    }

    // tooltip unico (sigue a la barra activa)
    Rectangle {
        visible: root._hover >= 0 && root._hover < root.bars.length
        readonly property real slotW: (root.width - root.padL - root.padR) / Math.max(1, root.bars.length)
        x: Math.max(2, Math.min(root.padL + (root._hover + 0.5) * slotW - width / 2, root.width - width - 2))
        y: 0
        width: tipText.implicitWidth + 16
        height: 24
        color: Theme.panelDeep
        border.color: Theme.accent
        border.width: 1
        z: 5
        Text {
            id: tipText
            anchors.centerIn: parent
            text: (root._hover >= 0 && root._hover < root.bars.length)
                  ? (root.bars[root._hover].hint || root.bars[root._hover].label) : ""
            color: Theme.highlight
            font.family: Theme.fNum
            font.pixelSize: 13
            font.weight: Font.DemiBold
        }
    }
}
