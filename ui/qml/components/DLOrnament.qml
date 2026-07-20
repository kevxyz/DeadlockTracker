import QtQuick
import "../theme"

// Divisor art deco: linea - rombo - linea.
Item {
    id: root
    property color tint: Theme.brass
    property bool dots: true
    implicitWidth: 120
    implicitHeight: 10

    Rectangle {
        anchors.left: parent.left
        anchors.right: leftDot.left
        anchors.rightMargin: 6
        anchors.verticalCenter: parent.verticalCenter
        height: 1
        color: Theme.alpha(root.tint, 0.55)
    }
    Rectangle {
        id: leftDot
        visible: root.dots
        width: 3; height: 3; rotation: 45
        color: Theme.alpha(root.tint, 0.8)
        anchors.right: diamond.left
        anchors.rightMargin: 6
        anchors.verticalCenter: parent.verticalCenter
    }
    Rectangle {
        id: diamond
        width: 8; height: 8; rotation: 45
        anchors.centerIn: parent
        color: root.tint
    }
    Rectangle {
        id: rightDot
        visible: root.dots
        width: 3; height: 3; rotation: 45
        color: Theme.alpha(root.tint, 0.8)
        anchors.left: diamond.right
        anchors.leftMargin: 7
        anchors.verticalCenter: parent.verticalCenter
    }
    Rectangle {
        anchors.left: rightDot.right
        anchors.right: parent.right
        anchors.leftMargin: 6
        anchors.verticalCenter: parent.verticalCenter
        height: 1
        color: Theme.alpha(root.tint, 0.55)
    }
}
