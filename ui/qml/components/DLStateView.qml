import QtQuick
import "../theme"

// Estados de pantalla: loading (esqueleto), empty, error y offline con accion.
Item {
    id: root
    property string state: "loading"        // loading | empty | error | offline
    property string title: ""
    property string message: ""
    property string buttonText: qsTr("Reintentar")
    property bool showButton: true
    signal action()

    readonly property bool isLoading: state === "loading"
    readonly property string iconName: state === "offline" ? "wifi-off"
        : state === "error" ? "alert" : state === "empty" ? "diamond" : "clock"
    readonly property color tint: state === "error" ? Theme.lossLight
        : state === "offline" ? Theme.textDim : Theme.accent
    readonly property string defaultTitle: state === "offline" ? qsTr("Sin conexión")
        : state === "error" ? qsTr("Algo salió mal")
        : state === "empty" ? qsTr("Sin datos") : ""

    // ---------------------------------------------------------- carga
    Column {
        anchors.fill: parent
        visible: root.isLoading
        spacing: 14

        Item {
            width: parent.width
            height: 40
            DLLoading {
                anchors.left: parent.left
                anchors.verticalCenter: parent.verticalCenter
                label: qsTr("Cargando…")
            }
        }
        Row {
            width: parent.width
            spacing: 12
            Repeater {
                model: 4
                DLSkeleton { width: (parent.width - 36) / 4; height: 92; radius: Theme.radius }
            }
        }
        DLSkeleton { width: parent.width; height: 210; radius: Theme.radiusLg }
        Repeater {
            model: 4
            DLSkeleton { width: parent.width; height: 44; radius: Theme.radiusSm }
        }
    }

    // ---------------------------------------------------------- vacio / error / offline
    Column {
        visible: !root.isLoading
        anchors.centerIn: parent
        width: Math.min(parent.width, 460)
        spacing: 12

        DLOrnament {
            width: 170
            height: 10
            anchors.horizontalCenter: parent.horizontalCenter
            tint: Theme.accent
        }
        Item {
            width: parent.width
            height: 54
            DLIcon {
                name: root.iconName
                size: 38
                tint: root.tint
                anchors.centerIn: parent
                SequentialAnimation on opacity {
                    running: !root.isLoading && Theme.effects && Theme.motion && root.visible
                    loops: Animation.Infinite
                    NumberAnimation { from: 0.65; to: 1.0; duration: 1400; easing.type: Easing.InOutSine }
                    NumberAnimation { from: 1.0; to: 0.65; duration: 1400; easing.type: Easing.InOutSine }
                }
            }
        }
        Text {
            width: parent.width
            horizontalAlignment: Text.AlignHCenter
            text: root.title !== "" ? root.title : root.defaultTitle
            color: Theme.text
            font.family: Theme.fDisplay
            font.pixelSize: 32
            font.letterSpacing: 1.6
            font.capitalization: Font.AllUppercase
        }
        Text {
            width: parent.width
            visible: root.message !== ""
            horizontalAlignment: Text.AlignHCenter
            wrapMode: Text.WordWrap
            text: root.message
            color: Theme.textDim
            font.family: Theme.fBody
            font.pixelSize: Theme.fsBody
            lineHeight: 1.25
        }
        Item {
            width: parent.width
            height: root.showButton ? 46 : 0
            visible: root.showButton
            DLButton {
                anchors.centerIn: parent
                text: root.buttonText
                icon: root.state === "offline" ? "refresh" : "refresh"
                onClicked: root.action()
            }
        }
    }
}
