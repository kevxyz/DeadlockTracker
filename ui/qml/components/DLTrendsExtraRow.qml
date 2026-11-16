import QtQuick
import "../theme"

// Fila de Tendencias: modos de juego, mejores horarios y etiquetas.
Row {
    id: root
    property var d: ({})
    property var modes: (d && d.modes) || []
    property var hours: (d && d.hours) || []
    property var tags: (d && d.tags) || []
    spacing: 14
    height: 238

    function modeIcon(key) {
        if (key === "ranked") return "target"
        if (key === "brawl") return "swords"
        if (key === "normal") return "shield"
        return "globe"
    }
    function modeColor(key) {
        if (key === "ranked") return Theme.gold
        if (key === "brawl") return Theme.spirit
        if (key === "normal") return Theme.accent
        return Theme.textDim
    }
    function clampPct(value) {
        return Math.max(0, Math.min(1, Number(value || 0)))
    }

    // ---------------------------------------------------------- modos
    DLPanel {
        width: Math.round((root.width - 28) * 0.34)
        height: 238
        title: qsTr("Modos de juego")
        subtitle: qsTr("winrate por tipo de cola")
        icon: "shield"

        Column {
            width: parent.width
            spacing: 4
            Repeater {
                model: root.modes.slice(0, 4)
                Item {
                    width: parent.width
                    height: 29
                    readonly property color tint: root.modeColor(modelData.key)
                    Rectangle {
                        x: 0; y: 1
                        width: 22; height: 22
                        radius: 6
                        color: Theme.alpha(parent.tint, 0.15)
                        border.width: 1
                        border.color: Theme.alpha(parent.tint, 0.45)
                        DLIcon {
                            anchors.centerIn: parent
                            name: root.modeIcon(modelData.key)
                            size: 13
                            tint: parent.parent.tint
                        }
                    }
                    Text {
                        x: 30
                        width: parent.width - 30 - 162
                        anchors.verticalCenter: parent.verticalCenter
                        anchors.verticalCenterOffset: -4
                        text: modelData.label
                        color: Theme.text
                        font.family: Theme.fBody
                        font.pixelSize: 14
                        elide: Text.ElideRight
                    }
                    Text {
                        x: parent.width - 150
                        width: 74
                        anchors.verticalCenter: parent.verticalCenter
                        anchors.verticalCenterOffset: -4
                        horizontalAlignment: Text.AlignRight
                        text: modelData.games + qsTr(" partidas")
                        color: Theme.textDim
                        font.family: Theme.fBody
                        font.pixelSize: 13
                    }
                    Text {
                        x: parent.width - 70
                        width: 70
                        anchors.verticalCenter: parent.verticalCenter
                        anchors.verticalCenterOffset: -4
                        horizontalAlignment: Text.AlignRight
                        text: modelData.winRateText
                        color: modelData.winRate >= 0.5 ? Theme.winLight : Theme.lossLight
                        font.family: Theme.fNum
                        font.weight: Font.Bold
                        font.pixelSize: 17
                    }
                    Rectangle {
                        x: 30; y: parent.height - 3
                        width: parent.width - 30
                        height: 2
                        radius: 1
                        color: Theme.alpha(Theme.bg0, 0.8)
                        Rectangle {
                            width: parent.width * root.clampPct(modelData.winRate)
                            height: parent.height
                            radius: 1
                            color: parent.parent.tint
                        }
                    }
                }
            }
            Text {
                visible: root.modes.length === 0
                width: parent.width
                wrapMode: Text.WordWrap
                text: qsTr("Sin partidas para separar por modo.")
                color: Theme.textDim
                font.family: Theme.fBody
                font.pixelSize: 14
            }
        }
    }

    // ---------------------------------------------------------- horarios
    DLPanel {
        width: Math.round((root.width - 28) * 0.33)
        height: 238
        title: qsTr("Mejores horarios")
        subtitle: qsTr("franjas de 3 horas con 3+ partidas")
        icon: "sun"

        Column {
            width: parent.width
            spacing: 5
            Repeater {
                model: root.hours.slice(0, 3)
                Item {
                    width: parent.width
                    height: 32
                    readonly property color tint: index === 0 ? Theme.gold : (index === 1 ? Theme.accent : Theme.brass)
                    Rectangle {
                        x: 0; y: 2
                        width: 22; height: 22
                        radius: 11
                        color: Theme.alpha(parent.tint, 0.16)
                        border.width: 1
                        border.color: Theme.alpha(parent.tint, 0.55)
                        Text {
                            anchors.centerIn: parent
                            text: String(index + 1)
                            color: parent.parent.tint
                            font.family: Theme.fNum
                            font.weight: Font.Bold
                            font.pixelSize: 15
                        }
                    }
                    Text {
                        x: 30
                        width: parent.width - 30 - 146
                        anchors.verticalCenter: parent.verticalCenter
                        anchors.verticalCenterOffset: -4
                        text: modelData.label
                        color: Theme.text
                        font.family: Theme.fNum
                        font.weight: Font.DemiBold
                        font.pixelSize: 16
                        elide: Text.ElideRight
                    }
                    Text {
                        x: parent.width - 140
                        width: 64
                        anchors.verticalCenter: parent.verticalCenter
                        anchors.verticalCenterOffset: -4
                        horizontalAlignment: Text.AlignRight
                        text: modelData.games + qsTr(" part.")
                        color: Theme.textDim
                        font.family: Theme.fBody
                        font.pixelSize: 13
                    }
                    Text {
                        x: parent.width - 70
                        width: 70
                        anchors.verticalCenter: parent.verticalCenter
                        anchors.verticalCenterOffset: -4
                        horizontalAlignment: Text.AlignRight
                        text: modelData.winRateText
                        color: modelData.winRate >= 0.5 ? Theme.winLight : Theme.lossLight
                        font.family: Theme.fNum
                        font.weight: Font.Bold
                        font.pixelSize: 17
                    }
                    Rectangle {
                        x: 30; y: parent.height - 3
                        width: parent.width - 30
                        height: 2
                        radius: 1
                        color: Theme.alpha(Theme.bg0, 0.8)
                        Rectangle {
                            width: parent.width * root.clampPct(modelData.winRate)
                            height: parent.height
                            radius: 1
                            color: parent.parent.tint
                        }
                    }
                }
            }
            Text {
                visible: root.hours.length === 0
                width: parent.width
                wrapMode: Text.WordWrap
                text: qsTr("Juega más partidas en una misma franja para ver tu mejor horario.")
                color: Theme.textDim
                font.family: Theme.fBody
                font.pixelSize: 14
            }
        }
    }

    // ---------------------------------------------------------- etiquetas
    DLPanel {
        width: root.width - Math.round((root.width - 28) * 0.34) - Math.round((root.width - 28) * 0.33) - 28
        height: 238
        title: qsTr("Etiquetas")
        subtitle: qsTr("winrate de las partidas con cada etiqueta")
        icon: "tag"

        Column {
            width: parent.width
            spacing: 4
            Repeater {
                model: root.tags.slice(0, 4)
                Item {
                    width: parent.width
                    height: 29
                    readonly property color tint: index % 2 === 0 ? Theme.accent : Theme.gold
                    Rectangle {
                        x: 0; y: 1
                        width: 22; height: 22
                        radius: 6
                        color: Theme.alpha(parent.tint, 0.14)
                        border.width: 1
                        border.color: Theme.alpha(parent.tint, 0.45)
                        DLIcon {
                            anchors.centerIn: parent
                            name: "tag"
                            size: 13
                            tint: parent.parent.tint
                        }
                    }
                    Text {
                        x: 30
                        width: parent.width - 30 - 140
                        anchors.verticalCenter: parent.verticalCenter
                        anchors.verticalCenterOffset: -4
                        text: modelData.tag
                        color: Theme.text
                        font.family: Theme.fBody
                        font.pixelSize: 14
                        elide: Text.ElideRight
                    }
                    Text {
                        x: parent.width - 134
                        width: 60
                        anchors.verticalCenter: parent.verticalCenter
                        anchors.verticalCenterOffset: -4
                        horizontalAlignment: Text.AlignRight
                        text: modelData.games + qsTr(" part.")
                        color: Theme.textDim
                        font.family: Theme.fBody
                        font.pixelSize: 13
                    }
                    Text {
                        x: parent.width - 70
                        width: 70
                        anchors.verticalCenter: parent.verticalCenter
                        anchors.verticalCenterOffset: -4
                        horizontalAlignment: Text.AlignRight
                        text: modelData.winRateText
                        color: modelData.winRate >= 0.5 ? Theme.winLight : Theme.lossLight
                        font.family: Theme.fNum
                        font.weight: Font.Bold
                        font.pixelSize: 17
                    }
                    Rectangle {
                        x: 30; y: parent.height - 3
                        width: parent.width - 30
                        height: 2
                        radius: 1
                        color: Theme.alpha(Theme.bg0, 0.8)
                        Rectangle {
                            width: parent.width * root.clampPct(modelData.winRate)
                            height: parent.height
                            radius: 1
                            color: parent.parent.tint
                        }
                    }
                }
            }
            Text {
                visible: root.tags.length === 0
                width: parent.width
                wrapMode: Text.WordWrap
                text: qsTr("Añade notas o etiquetas a tus partidas para ver su rendimiento aquí.")
                color: Theme.textDim
                font.family: Theme.fBody
                font.pixelSize: 14
            }
        }
    }
}
