import QtQuick
import "../theme"

// Imagen viva: aparece con fundido, hace fundido cruzado al cambiar de fuente,
// flota o respira en reposo y se acerca al pasar el raton. Respeta "Reducir movimiento".
Item {
    id: root
    property string source: ""
    property int fillMode: Image.PreserveAspectFit
    property int hAlign: Image.AlignHCenter
    property int vAlign: Image.AlignBottom
    property bool zoomOnHover: false
    property bool hovered: false
    property bool floatMotion: false
    property bool breathe: false
    property real hoverScale: 1.04
    property int sourceSizeW: 0
    property int sourceSizeH: 0
    property int fadeDur: Theme.durSlow

    readonly property bool ready: front.status === Image.Ready && source !== ""
    readonly property bool activeMotion: Theme.motion && Theme.effects && root.visible
    readonly property bool hoverActive: root.visible && root.zoomOnHover && root.hovered && Theme.motion

    property string _lastGood: ""
    property real _floatY: 0

    onReadyChanged: if (ready) _lastGood = front.source
    onSourceChanged: {
        if (Theme.motion && _lastGood !== "" && _lastGood !== source && front.status !== Image.Error) {
            prev.source = _lastGood
            prev.opacity = 1
            prevFade.restart()
        } else {
            prev.opacity = 0
        }
    }

    Item {
        id: layer
        anchors.fill: parent
        opacity: 1
        scale: root.hoverActive ? root.hoverScale : 1
        transform: Translate { y: (root.floatMotion && root.activeMotion && root.ready) ? root._floatY : 0 }
        Behavior on scale {
            enabled: Theme.motion
            NumberAnimation { duration: Theme.durBase; easing.type: Easing.OutCubic }
        }
        SequentialAnimation on opacity {
            running: root.breathe && root.activeMotion && root.ready
            loops: Animation.Infinite
            NumberAnimation { from: 1.0; to: 0.62; duration: 2400; easing.type: Easing.InOutSine }
            NumberAnimation { from: 0.62; to: 1.0; duration: 2400; easing.type: Easing.InOutSine }
        }

        // capa anterior: queda debajo mientras la nueva aparece
        Image {
            id: prev
            anchors.fill: parent
            fillMode: root.fillMode
            horizontalAlignment: root.hAlign
            verticalAlignment: root.vAlign
            sourceSize.width: root.sourceSizeW
            sourceSize.height: root.sourceSizeH
            asynchronous: true
            cache: true
            smooth: true
            opacity: 0
        }
        Image {
            id: front
            anchors.fill: parent
            fillMode: root.fillMode
            horizontalAlignment: root.hAlign
            verticalAlignment: root.vAlign
            source: root.source
            sourceSize.width: root.sourceSizeW
            sourceSize.height: root.sourceSizeH
            asynchronous: true
            cache: true
            smooth: true
            opacity: status === Image.Ready ? 1 : 0
            Behavior on opacity {
                enabled: Theme.motion
                NumberAnimation { duration: root.fadeDur; easing.type: Easing.OutCubic }
            }
        }
    }

    NumberAnimation {
        id: prevFade
        target: prev
        property: "opacity"
        from: 1
        to: 0
        duration: Theme.durSlow
        easing.type: Easing.OutCubic
    }
    SequentialAnimation on _floatY {
        running: root.floatMotion && root.activeMotion && root.ready
        loops: Animation.Infinite
        NumberAnimation { from: -4; to: 4; duration: 2400; easing.type: Easing.InOutSine }
        NumberAnimation { from: 4; to: -4; duration: 2400; easing.type: Easing.InOutSine }
    }
}
