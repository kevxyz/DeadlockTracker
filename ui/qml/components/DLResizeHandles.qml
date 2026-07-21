import QtQuick
import "../theme"

// Bordes y esquinas para redimensionar con startSystemResize (como una ventana nativa).
Item {
    id: root
    property int edge: 5

    MouseArea { x: 0; y: 0; width: root.edge; height: parent.height; cursorShape: Qt.SizeHorCursor; onPressed: Window.window.startSystemResize(Qt.LeftEdge) }
    MouseArea { x: parent.width - root.edge; y: 0; width: root.edge; height: parent.height; cursorShape: Qt.SizeHorCursor; onPressed: Window.window.startSystemResize(Qt.RightEdge) }
    MouseArea { x: 0; y: 0; width: parent.width; height: root.edge; cursorShape: Qt.SizeVerCursor; onPressed: Window.window.startSystemResize(Qt.TopEdge) }
    MouseArea { x: 0; y: parent.height - root.edge; width: parent.width; height: root.edge; cursorShape: Qt.SizeVerCursor; onPressed: Window.window.startSystemResize(Qt.BottomEdge) }
    MouseArea { x: 0; y: 0; width: root.edge + 3; height: root.edge + 3; cursorShape: Qt.SizeFDiagCursor; onPressed: Window.window.startSystemResize(Qt.LeftEdge | Qt.TopEdge) }
    MouseArea { x: parent.width - root.edge - 3; y: 0; width: root.edge + 3; height: root.edge + 3; cursorShape: Qt.SizeBDiagCursor; onPressed: Window.window.startSystemResize(Qt.RightEdge | Qt.TopEdge) }
    MouseArea { x: 0; y: parent.height - root.edge - 3; width: root.edge + 3; height: root.edge + 3; cursorShape: Qt.SizeBDiagCursor; onPressed: Window.window.startSystemResize(Qt.LeftEdge | Qt.BottomEdge) }
    MouseArea { x: parent.width - root.edge - 3; y: parent.height - root.edge - 3; width: root.edge + 3; height: root.edge + 3; cursorShape: Qt.SizeFDiagCursor; onPressed: Window.window.startSystemResize(Qt.RightEdge | Qt.BottomEdge) }
}
