import QtQuick
import "../theme"

// Ficha de heroe en un parche: retrato, flecha de direccion y cantidad de cambios.
// Verde = mejorado, rojo = nerfeado, dorado = mixto, gris = arreglo/ajuste.
Item {
    id: root
    property var hero: ({})
    property bool active: false
    signal clicked()

    readonly property bool hovered: mouse.containsMouse
    readonly property string tone: String(root.hero.tone || "adjust")
    readonly property color tint: tone === "buff" ? Theme.win
        : tone === "nerf" ? Theme.lossLight
        : tone === "mixed" ? Theme.gold
        : tone === "fix" ? Theme.textDim : Theme.accent
    readonly property string iconName: tone === "buff" ? "arrow-up"
        : tone === "nerf" ? "arrow-down"
        : tone === "fix" ? "check" : "swap"

    width: 168
    height: 176
    scale: hovered && Theme.motion ? 1.03 : 1
    Behavior on scale {
        enabled: Theme.motion
        NumberAnimation { duration: Theme.durFast; easing.type: Easing.OutCubic }
    }

    opacity: 0
    Component.onCompleted: {
        if (Theme.motion) appear.start()
        else opacity = 1
    }
    NumberAnimation {
        id: appear
        target: root
        property: "opacity"
        from: 0
        to: 1
        duration: Theme.durBase
        easing.type: Easing.OutCubic
    }

    DLSurface {
        anchors.fill: parent
        corner: Theme.radius
        showAccent: false
        highlighted: root.active
        accent: root.tint
        fillTop: Theme.alpha(root.tint, root.active ? 0.30 : (root.hovered ? 0.22 : 0.14))
        fillBottom: Theme.panelDeep
        line: root.active ? Theme.alpha(root.tint, 0.85) : Theme.alpha(Theme.text, 0.10)
    }
    Rectangle {
        visible: Theme.effects
        x: parent.width - 66; y: -20
        width: 34; height: parent.height + 40
        rotation: 20
        color: Theme.alpha(root.tint, 0.07)
    }

    DLAnimatedImage {
        id: art
        x: 6; y: 26
        width: parent.width - 12
        height: 108
        source: String(root.hero.art || "")
        visible: source !== ""
        fillMode: Image.PreserveAspectFit
        hAlign: Image.AlignHCenter
        vAlign: Image.AlignBottom
        hovered: root.hovered
        zoomOnHover: true
        hoverScale: 1.06
        sourceSizeW: Math.round(width * 1.5)
        sourceSizeH: Math.round(height * 1.5)
    }
    Text {
        visible: !art.ready
        anchors.horizontalCenter: parent.horizontalCenter
        y: 44
        text: String(root.hero.name || "?").substring(0, 2).toUpperCase()
        color: Theme.mix(root.hero.accent || Theme.accent, Theme.text, 0.4)
        font.family: Theme.fDisplay
        font.pixelSize: 38
    }

    Rectangle {
        x: 8; y: 8
        width: badgeRow.implicitWidth + 14
        height: 24
        radius: 12
        color: Theme.alpha(root.tint, 0.20)
        border.color: Theme.alpha(root.tint, 0.55)
        border.width: 1
        Row {
            id: badgeRow
            anchors.centerIn: parent
            spacing: 3
            DLIcon {
                name: root.iconName
                size: 13
                tint: root.tint
                anchors.verticalCenter: parent.verticalCenter
            }
            Text {
                text: String(root.hero.total || 0)
                color: root.tint
                font.family: Theme.fNum
                font.weight: Font.Bold
                font.pixelSize: 15
                anchors.verticalCenter: parent.verticalCenter
            }
        }
    }

    Text {
        x: 8; y: 138
        width: parent.width - 16
        horizontalAlignment: Text.AlignHCenter
        text: String(root.hero.name || "").toUpperCase()
        color: Theme.text
        font.family: Theme.fDisplay
        font.pixelSize: 15
        font.letterSpacing: 1.1
        elide: Text.ElideRight
    }
    Rectangle {
        x: 12; y: parent.height - 3
        width: parent.width - 24; height: 2
        radius: 1
        color: Theme.alpha(root.tint, 0.7)
    }

    MouseArea {
        id: mouse
        anchors.fill: parent
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        onClicked: root.clicked()
    }
}
