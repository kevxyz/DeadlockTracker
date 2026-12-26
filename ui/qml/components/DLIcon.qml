import QtQuick
import "../theme"

// Icono SVG propio (trazo uniforme) teñido con el color del tema.
// El tinte lo aplica el proveedor de imagenes "dlicons" (cache en memoria).
Image {
    id: root
    property string name: ""
    property color tint: Theme.textDim
    property int size: 18

    readonly property string tintHex: {
        function h(v) {
            var s = Math.round(Math.max(0, Math.min(1, v)) * 255).toString(16)
            return s.length < 2 ? "0" + s : s
        }
        return h(root.tint.r) + h(root.tint.g) + h(root.tint.b)
    }

    source: name !== "" ? (Theme.customIconUrl(name) !== "" ? Theme.customIconUrl(name) : "image://dlicons/" + Theme.iconFor(name) + "/" + tintHex) : ""
    width: size
    height: size
    fillMode: Image.PreserveAspectFit
    smooth: true
    cache: Theme.customIconUrl(name) === ""
    asynchronous: false
}
