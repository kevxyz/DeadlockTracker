pragma Singleton
import QtQuick
import "themes.js" as Themes

// Tokens visuales unicos de la app. Ninguna pantalla escribe colores ni tiempos a mano.
// La paleta activa la elige el usuario en Ajustes (App.theme) y se aplica con applyTheme().
QtObject {
    id: root

    property string themeId: "grey-talon"
    property string emblem: "arrow"
    property string effect: "feathers"
    property string heroKey: "grey-talon"
    property string themeLogo: ""
    property var iconOverrides: ({})
    property string customBackground: ""
    property var customIcons: ({})

    // --- tinta y piedra (del mas oscuro al mas elevado)
    property color bg0: "#060909"
    property color bg1: "#0A1011"
    property color bg2: "#0F1819"
    property color bg3: "#162426"
    property color bgHover: "#1D3032"
    property color panel: "#0C1415"
    property color panelDeep: "#070C0D"

    // --- acento, hueso y oro
    property color accent: "#6FBFA0"
    property color accentDeep: "#1E5C52"
    property color accentSoft: "#A9DCC4"
    property color gold: "#D2A75C"
    property color highlight: "#F2E8CF"
    property color brass: "#8E7C55"
    property color brassDim: "#4C4636"

    // --- texto
    property color text: "#ECE5D4"
    property color textDim: "#A5A99C"
    property color textMute: "#6C7972"

    // Transicion suave de paleta al cambiar de tema (600 ms). Se activa tras el primer pintado.
    property bool _themeReady: false
    Behavior on bg0 { enabled: root._themeReady && root.motion; ColorAnimation { duration: Theme.durTheme; easing.type: Easing.InOutCubic } }
    Behavior on bg1 { enabled: root._themeReady && root.motion; ColorAnimation { duration: Theme.durTheme; easing.type: Easing.InOutCubic } }
    Behavior on bg2 { enabled: root._themeReady && root.motion; ColorAnimation { duration: Theme.durTheme; easing.type: Easing.InOutCubic } }
    Behavior on bg3 { enabled: root._themeReady && root.motion; ColorAnimation { duration: Theme.durTheme; easing.type: Easing.InOutCubic } }
    Behavior on bgHover { enabled: root._themeReady && root.motion; ColorAnimation { duration: Theme.durTheme; easing.type: Easing.InOutCubic } }
    Behavior on panel { enabled: root._themeReady && root.motion; ColorAnimation { duration: Theme.durTheme; easing.type: Easing.InOutCubic } }
    Behavior on panelDeep { enabled: root._themeReady && root.motion; ColorAnimation { duration: Theme.durTheme; easing.type: Easing.InOutCubic } }
    Behavior on accent { enabled: root._themeReady && root.motion; ColorAnimation { duration: Theme.durTheme; easing.type: Easing.InOutCubic } }
    Behavior on accentDeep { enabled: root._themeReady && root.motion; ColorAnimation { duration: Theme.durTheme; easing.type: Easing.InOutCubic } }
    Behavior on accentSoft { enabled: root._themeReady && root.motion; ColorAnimation { duration: Theme.durTheme; easing.type: Easing.InOutCubic } }
    Behavior on gold { enabled: root._themeReady && root.motion; ColorAnimation { duration: Theme.durTheme; easing.type: Easing.InOutCubic } }
    Behavior on highlight { enabled: root._themeReady && root.motion; ColorAnimation { duration: Theme.durTheme; easing.type: Easing.InOutCubic } }
    Behavior on brass { enabled: root._themeReady && root.motion; ColorAnimation { duration: Theme.durTheme; easing.type: Easing.InOutCubic } }
    Behavior on brassDim { enabled: root._themeReady && root.motion; ColorAnimation { duration: Theme.durTheme; easing.type: Easing.InOutCubic } }
    Behavior on text { enabled: root._themeReady && root.motion; ColorAnimation { duration: Theme.durTheme; easing.type: Easing.InOutCubic } }
    Behavior on textDim { enabled: root._themeReady && root.motion; ColorAnimation { duration: Theme.durTheme; easing.type: Easing.InOutCubic } }
    Behavior on textMute { enabled: root._themeReady && root.motion; ColorAnimation { duration: Theme.durTheme; easing.type: Easing.InOutCubic } }

    // --- equipos: Hidden King (oro) y Archmother (azul)
    readonly property color amber: "#E7A04A"
    readonly property color sapphire: "#4E90DB"
    readonly property color teamKing: "#E7A04A"
    readonly property color teamMother: "#4E90DB"

    // --- objetos y recursos
    readonly property color weapon: "#E8892B"
    readonly property color vitality: "#7CC47A"
    readonly property color spirit: "#B183E6"
    readonly property color souls: "#5BC9D8"

    // --- resultado
    readonly property color win: "#67BE97"
    readonly property color winLight: "#A6E3C4"
    readonly property color loss: "#B8483D"
    readonly property color lossLight: "#F08C79"

    // --- tipografia oficial de Deadlock (Radiance / Radiance M, en assets/fonts)
    readonly property string fDisplay: "Radiance"
    readonly property string fBody: "Radiance"
    readonly property string fNum: "RadianceM"
    readonly property string fPoster: "Radiance"

    readonly property int fsMicro: 13
    readonly property int fsKicker: 13
    readonly property int fsSmall: 13
    readonly property int fsBody: 15
    readonly property int fsLabel: 13
    readonly property int fsH2: 24
    readonly property int fsH1: 42
    readonly property int fsHero: 62
    readonly property int fsNumber: 46

    // --- espaciado
    readonly property int s1: 4
    readonly property int s2: 8
    readonly property int s3: 12
    readonly property int s4: 16
    readonly property int s5: 20
    readonly property int s6: 24
    readonly property int s8: 32
    // densidad: "Vista compacta" (App.compactMode) reduce controles, filas y margenes
    property bool compact: false
    readonly property int pagePad: compact ? 24 : 32
    readonly property int sidebarW: 250
    readonly property int sidebarMiniW: 64
    readonly property int titleBarH: 46
    readonly property int controlH: compact ? 32 : 38
    readonly property int rowH: compact ? 38 : 46

    // --- radios (superficies suaves; el corte angular queda solo para acentos)
    readonly property int radiusSm: 6
    readonly property int radius: 10
    readonly property int radiusLg: 14

    // --- movimiento: pausado y suave (hover 300 ms; pantallas y temas 500-800 ms)
    readonly property int durFast: 300
    readonly property int durHover: 300
    readonly property int durBase: 500
    readonly property int durSlow: 650
    readonly property int durScreen: 650
    readonly property int durTheme: 600
    readonly property int durReveal: 720
    readonly property int durAmbient: 8000
    readonly property int durCount: 900
    readonly property int stagger: 30
    readonly property int maxStagger: 8

    // --- estado en tiempo real (lo enlaza Main.qml)
    property bool reduceMotion: false
    property bool performanceMode: false
    property bool suspended: false
    readonly property bool motion: !reduceMotion && !performanceMode && !suspended
    readonly property bool effects: !performanceMode

    // --- recursos
    readonly property string assetRoot: Qt.resolvedUrl("../../../assets/")
    readonly property string texRoot: assetRoot + "textures/"
    readonly property string iconRoot: assetRoot + "icons/"
    readonly property string heroArt: heroKey !== "" ? assetRoot + "themes/heroes/" + heroKey + ".webp" : ""

    function themeList() {
        return Themes.list
    }

    // Icono activo segun el tema (los temas pueden cambiar iconos por guinos propios)
    function iconFor(name) {
        return iconOverrides[name] || name
    }

    // URL local a partir de una ruta de archivo (Windows o POSIX)
    function fileUrl(path) {
        var s = String(path || "").replace(/\\/g, "/")
        if (s === "") return ""
        if (s.indexOf("file:") === 0) return s
        if (s.charAt(0) !== "/") s = "/" + s
        return "file://" + encodeURI(s).replace(/#/g, "%23").replace(/\?/g, "%3F")
    }

    // Imagen propia elegida para un icono del tema personalizado
    function customIconUrl(name) {
        var p = customIcons && customIcons[name] ? String(customIcons[name]) : ""
        return p !== "" ? fileUrl(p) : ""
    }

    // Aplica la paleta de un tema del catalogo; un id desconocido cae al tema base.
    function applyTheme(id) {
        var t = Themes.byId(id)
        themeId = t.id
        emblem = t.emblem
        effect = t.effect
        heroKey = t.hero
        themeLogo = t.logo || ""
        iconOverrides = t.icons || ({})
        customBackground = ""
        customIcons = ({})
        bg0 = t.bg0
        bg1 = t.bg1
        bg2 = t.bg2
        bg3 = t.bg3
        bgHover = t.bgHover
        panel = t.panel
        panelDeep = t.panelDeep
        accent = t.accent
        accentDeep = t.accentDeep
        accentSoft = t.accentSoft
        gold = t.gold
        highlight = t.highlight
        brass = t.brass
        brassDim = t.brassDim
        text = t.text
        textDim = t.textDim
        textMute = t.textMute
    }

    // Aplica una paleta personalizada importada o editada en Ajustes.
    function applyCustomTheme(theme) {
        if (!theme) return
        var colors = theme.colors || theme
        themeId = "custom"
        emblem = "diamond"
        effect = "embers"
        heroKey = "grey-talon"
        themeLogo = ""
        iconOverrides = ({})
        customBackground = theme.background ? fileUrl(theme.background) : ""
        customIcons = theme.icons && typeof theme.icons === "object" ? theme.icons : ({})
        bg0 = colors.bg0 || "#060909"
        bg1 = colors.bg1 || "#0A1011"
        bg2 = colors.bg2 || "#0F1819"
        bg3 = colors.bg3 || "#162426"
        bgHover = colors.bgHover || "#1D3032"
        panel = colors.panel || "#0C1415"
        panelDeep = colors.panelDeep || "#070C0D"
        accent = colors.accent || "#6FBFA0"
        accentDeep = colors.accentDeep || "#1E5C52"
        accentSoft = colors.accentSoft || "#A9DCC4"
        gold = colors.gold || "#D2A75C"
        highlight = colors.highlight || "#F2E8CF"
        brass = colors.brass || "#8E7C55"
        brassDim = colors.brassDim || "#4C4636"
        text = colors.text || "#ECE5D4"
        textDim = colors.textDim || "#A5A99C"
        textMute = colors.textMute || "#6C7972"
    }

    function alpha(c, a) {
        return Qt.rgba(c.r, c.g, c.b, a)
    }

    function mix(a, b, t) {
        return Qt.rgba(a.r + (b.r - a.r) * t, a.g + (b.g - a.g) * t, a.b + (b.b - a.b) * t, 1)
    }

    Component.onCompleted: {
        applyTheme(themeId)
        _themeReady = true
    }
}
