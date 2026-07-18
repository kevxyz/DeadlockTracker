import QtQuick
import "../theme"

// Retrato de heroe en placa angular con tinte del acento. Sin render: monograma.
Item {
    id: root
    property string art: ""
    property string heroName: ""
    property color accent: Theme.accent
    property real size: 64
    property bool showTick: true

    implicitWidth: size
    implicitHeight: size

    readonly property bool hasArt: art !== "" && pic.status === Image.Ready
    readonly property string initials: {
        var parts = String(heroName || "?").replace("&", " ").split(/\s+/)
        var out = ""
        for (var i = 0; i < parts.length && out.length < 2; i++) {
            if (parts[i].length > 0) out += parts[i].charAt(0)
        }
        return out.toUpperCase()
    }

    DLSurface {
        anchors.fill: parent
        corner: Math.max(5, Math.round(root.size * 0.16))
        fillTop: Theme.mix(Theme.panel, root.accent, 0.16)
        fillBottom: Theme.panelDeep
        line: Theme.alpha(root.accent, 0.45)
        showAccent: false
    }
    Image {
        id: pic
        anchors.fill: parent
        anchors.margins: Math.round(root.size * 0.08)
        source: root.art
        fillMode: Image.PreserveAspectFit
        horizontalAlignment: Image.AlignHCenter
        verticalAlignment: Image.AlignBottom
        asynchronous: true
        cache: true
        smooth: true
        sourceSize.width: Math.round(root.size * 2)
        sourceSize.height: Math.round(root.size * 2)
        visible: root.hasArt
        opacity: root.hasArt ? 1 : 0
        Behavior on opacity {
            enabled: Theme.motion
            NumberAnimation { duration: Theme.durSlow; easing.type: Easing.OutCubic }
        }
    }
    Text {
        visible: !root.hasArt
        anchors.centerIn: parent
        text: root.initials
        color: Theme.mix(root.accent, Theme.text, 0.35)
        font.family: Theme.fDisplay
        font.pixelSize: Math.round(root.size * 0.36)
    }
    Rectangle {
        visible: root.showTick
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.bottom: parent.bottom
        anchors.bottomMargin: Math.round(root.size * 0.075)
        width: Math.round(root.size * 0.32)
        height: 2
        color: root.accent
        opacity: 0.9
    }
}
