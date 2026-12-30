import QtQuick
import QtQuick.Dialogs
import Deadlock 1.0
import "../theme"
import "../components"

// Pantalla 6: Ajustes. Cuenta, apariencia/rendimiento, datos y acerca de.
Item {
    id: screen
    property int screenIndex: 5
    Component.onCompleted: Settings.refresh()

    function localPath(url) {
        var s = String(url)
        if (s.indexOf("file:") === 0) s = decodeURIComponent(s.replace(/^file:\/\/\//, ""))
        return s
    }
    FileDialog {
        id: importMatchesDialog
        title: qsTr("Importar partidas")
        nameFilters: ["Partidas (*.json *.csv)"]
        onAccepted: Settings.importFile(screen.localPath(selectedFile))
    }
    FileDialog {
        id: importThemeDialog
        title: qsTr("Importar tema")
        nameFilters: ["Temas (*.json)"]
        onAccepted: Settings.importCustomTheme(screen.localPath(selectedFile))
    }
    FileDialog {
        id: exportThemeDialog
        title: qsTr("Exportar tema")
        fileMode: FileDialog.SaveFile
        defaultSuffix: "json"
        nameFilters: ["Temas (*.json)"]
        onAccepted: Settings.exportCustomTheme(screen.localPath(selectedFile))
    }
    FileDialog {
        id: bgThemeDialog
        title: qsTr("Elegir imagen de fondo")
        nameFilters: ["Imágenes (*.png *.jpg *.jpeg *.webp *.bmp *.svg)"]
        onAccepted: App.setCustomThemeBackground(screen.localPath(selectedFile))
    }
    FileDialog {
        id: iconThemeDialog
        title: qsTr("Elegir imagen de icono")
        property string iconKey: ""
        nameFilters: ["Imágenes (*.png *.jpg *.jpeg *.webp *.bmp *.svg)"]
        onAccepted: App.setCustomThemeIcon(iconKey, screen.localPath(selectedFile))
    }
    ColorDialog {
        id: colorDialog
        title: qsTr("Elegir color")
        property string colorKey: "accent"
        selectedColor: "#000000"
        onAccepted: App.setCustomThemeColor(colorDialog.colorKey, selectedColor.toString())
    }
    Timer {
        id: themeNameTimer
        interval: 450
        repeat: false
        onTriggered: App.setCustomThemeName(themeNameField.text)
    }

    readonly property var colorSlots: [
        { key: "bg0", label: qsTr("Fondo 0") },
        { key: "bg1", label: qsTr("Fondo 1") },
        { key: "bg2", label: qsTr("Fondo 2") },
        { key: "bg3", label: qsTr("Fondo 3") },
        { key: "bgHover", label: qsTr("Fondo hover") },
        { key: "panel", label: qsTr("Panel") },
        { key: "panelDeep", label: qsTr("Panel profundo") },
        { key: "accent", label: qsTr("Acento") },
        { key: "accentDeep", label: qsTr("Acento profundo") },
        { key: "accentSoft", label: qsTr("Acento suave") },
        { key: "gold", label: qsTr("Oro") },
        { key: "highlight", label: qsTr("Brillo") },
        { key: "brass", label: qsTr("Latón") },
        { key: "brassDim", label: qsTr("Latón oscuro") },
        { key: "text", label: qsTr("Texto") },
        { key: "textDim", label: qsTr("Texto tenue") },
        { key: "textMute", label: qsTr("Texto apagado") }
    ]
    readonly property var iconSlots: [
        { key: "dashboard", label: qsTr("Resumen") },
        { key: "history", label: qsTr("Historial") },
        { key: "heroes", label: qsTr("Héroes") },
        { key: "trends", label: qsTr("Tendencias") },
        { key: "users", label: qsTr("Amigos") },
        { key: "patches", label: qsTr("Parches") },
        { key: "settings", label: qsTr("Ajustes") },
        { key: "search", label: qsTr("Buscar") },
        { key: "trophy", label: qsTr("Trofeo") },
        { key: "soul", label: qsTr("Almas") },
        { key: "weapon", label: qsTr("Arma") },
        { key: "volume", label: qsTr("Volumen") }
    ]

    function themeColor(key) {
        var colors = App.customTheme && App.customTheme.colors ? App.customTheme.colors : ({})
        return colors[key] || "#000000"
    }
    function hasCustomIcon(key) {
        var icons = App.customTheme && App.customTheme.icons ? App.customTheme.icons : ({})
        return !!icons[key]
    }

    readonly property var cornerOptions: [
        { value: "left-center", label: qsTr("Centro izquierda") },
        { value: "right-center", label: qsTr("Centro derecha") },
        { value: "top-left", label: qsTr("Arriba izquierda") },
        { value: "top-right", label: qsTr("Arriba derecha") },
        { value: "bottom-left", label: qsTr("Abajo izquierda") },
        { value: "bottom-right", label: qsTr("Abajo derecha") }
    ]
    readonly property int cornerIndex: {
        for (var i = 0; i < cornerOptions.length; i++) {
            if (cornerOptions[i].value === App.overlayCorner) return i
        }
        return 0
    }
    readonly property var intervalOptions: [
        { label: "1 min", value: 60 },
        { label: "2 min", value: 120 },
        { label: "5 min", value: 300 },
        { label: "10 min", value: 600 },
        { label: "30 min", value: 1800 },
        { label: "60 min", value: 3600 }
    ]
    readonly property int intervalIndex: {
        for (var i = 0; i < intervalOptions.length; i++) {
            if (intervalOptions[i].value === App.watchInterval) return i
        }
        return 3
    }
    readonly property var themeMoods: ({
        "grey-talon": qsTr("Verdigris y oro viejo"),
        "rem": qsTr("Sueño lavanda"),
        "infernus": qsTr("Brasas y humo"),
        "haze": qsTr("Humo violeta"),
        "wraith": qsTr("Espectro dorado"),
        "seven": qsTr("Tormenta eléctrica"),
        "yamato": qsTr("Tinta y carmesí"),
        "kelvin": qsTr("Hielo y escarcha"),
        "dynamo": qsTr("Polvo de estrellas"),
        "ivy": qsTr("Jade y piedra"),
        "lady-geist": qsTr("Sangre y fantasma"),
        "holliday": qsTr("Sol y pólvora"),
        "abrams": qsTr("Piedra y bronce"),
        "bebop": qsTr("Acero y chispa"),
        "calico": qsTr("Neón y estrellas"),
        "hidden-king": qsTr("Ámbar y oro viejo"),
        "archmother": qsTr("Zafiro y niebla azul")
    })
    readonly property var themeCards: {
        var list = Theme.themeList()
        var out = []
        for (var i = 0; i < list.length; i++) {
            var t = list[i]
            out.push({
                id: t.id, name: t.name, mood: themeMoods[t.id] || "",
                emblem: t.emblem, heroSource: Theme.assetRoot + "themes/heroes/" + t.hero + ".webp",
                logo: t.logo ? Theme.assetRoot + t.logo : "",
                bg0: t.bg0, panel: t.panel, accent: t.accent, gold: t.gold, text: t.text
            })
        }
        return out
    }

    // ------------------------------------------------------------- cabecera
    DLPageHeader {
        id: header
        x: Theme.pagePad
        y: 16
        width: parent.width - Theme.pagePad * 2
        height: 92
        index: "06"
        kicker: "Deadlock Ledger"
        title: qsTr("Ajustes")
        subtitle: qsTr("Cuenta, apariencia, datos y créditos")
    }

    Flickable {
        anchors.top: header.bottom
        anchors.topMargin: 10
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        anchors.leftMargin: Theme.pagePad
        anchors.rightMargin: Theme.pagePad
        anchors.bottomMargin: 12
        clip: true
        contentWidth: width
        contentHeight: col.height + 10
        boundsBehavior: Flickable.StopAtBounds
        opacity: 0
        Component.onCompleted: opacity = 1
        Behavior on opacity {
            enabled: Theme.motion
            NumberAnimation { duration: Theme.durBase; easing.type: Easing.OutCubic }
        }

        Column {
            id: col
            width: Math.min(parent.width, 1080)
            spacing: 14

            // ============================================== fila 0: tema
            DLEntrance {
                width: parent.width
                height: Math.ceil(screen.themeCards.length / 4) * 120 + 60
                order: 0
            DLPanel {
                width: parent.width
                height: Math.ceil(screen.themeCards.length / 4) * 120 + 60
                title: qsTr("Tema")
                subtitle: qsTr("Cada tema trae su héroe, fondo y efectos")
                icon: "palette"

                Grid {
                    id: themeGrid
                    width: parent.width
                    columns: 4
                    spacing: 12

                    Repeater {
                        model: screen.themeCards
                        DLThemeCard {
                            width: Math.floor((themeGrid.width - themeGrid.spacing * (themeGrid.columns - 1)) / themeGrid.columns)
                            height: 108
                            themeId: modelData.id
                            themeName: modelData.name
                            mood: modelData.mood
                            emblemName: modelData.emblem
                            heroSource: modelData.heroSource
                            cardBg: modelData.bg0
                            swPanel: modelData.panel
                            swAccent: modelData.accent
                            swGold: modelData.gold
                            swText: modelData.text
                            logoSource: modelData.logo || ""
                            selected: App.theme === modelData.id
                            onPicked: (id) => App.setTheme(id)
                        }
                    }
                }
            }
            }

            // ============================================== fila 0b: editor de tema
            DLEntrance {
                width: parent.width
                height: 720
                order: 1
                DLPanel {
                    id: editorPanel
                    width: parent.width
                    height: 720
                    title: qsTr("Editor de tema")
                    subtitle: qsTr("Colores, imagen de fondo e iconos con vista previa en vivo")
                    icon: "palette"

                    Column {
                        id: editorCol
                        width: parent.width
                        spacing: 10

                        Row {
                            width: parent.width
                            height: 40
                            spacing: 10
                            DLTextField {
                                id: themeNameField
                                width: 270
                                anchors.verticalCenter: parent.verticalCenter
                                placeholder: qsTr("Nombre del tema")
                                text: App.customTheme.name
                                onTextEdited: themeNameTimer.restart()
                                onAccepted: App.setCustomThemeName(themeNameField.text)
                            }
                            DLButton {
                                anchors.verticalCenter: parent.verticalCenter
                                compact: true
                                icon: "restore"
                                text: qsTr("Restablecer")
                                onClicked: App.resetCustomTheme()
                            }
                            DLButton {
                                anchors.verticalCenter: parent.verticalCenter
                                compact: true
                                icon: "download"
                                text: qsTr("Importar tema")
                                onClicked: importThemeDialog.open()
                            }
                            DLButton {
                                anchors.verticalCenter: parent.verticalCenter
                                compact: true
                                icon: "folder"
                                text: qsTr("Exportar tema")
                                onClicked: exportThemeDialog.open()
                            }
                        }

                        Text {
                            width: parent.width
                            elide: Text.ElideRight
                            text: qsTr("Haz clic en un color para abrirlo en el selector. Los cambios se guardan y se aplican al instante.")
                            color: Theme.textDim
                            font.family: Theme.fBody
                            font.pixelSize: 13
                        }

                        Grid {
                            id: colorGrid
                            width: parent.width
                            columns: 4
                            spacing: 10

                            Repeater {
                                model: screen.colorSlots
                                Item {
                                    width: Math.floor((colorGrid.width - colorGrid.spacing * (colorGrid.columns - 1)) / colorGrid.columns)
                                    height: 44
                                    Row {
                                        anchors.fill: parent
                                        spacing: 10
                                        Item {
                                            width: 30
                                            height: 30
                                            anchors.verticalCenter: parent.verticalCenter
                                            Rectangle {
                                                anchors.fill: parent
                                                radius: 6
                                                color: screen.themeColor(modelData.key)
                                                border.width: 1
                                                border.color: Theme.alpha(Theme.highlight, 0.4)
                                            }
                                            MouseArea {
                                                anchors.fill: parent
                                                hoverEnabled: true
                                                cursorShape: Qt.PointingHandCursor
                                                onClicked: {
                                                    colorDialog.colorKey = modelData.key
                                                    colorDialog.selectedColor = screen.themeColor(modelData.key)
                                                    colorDialog.open()
                                                }
                                            }
                                        }
                                        Column {
                                            anchors.verticalCenter: parent.verticalCenter
                                            width: parent.width - 40
                                            spacing: 0
                                            Text {
                                                width: parent.width
                                                text: modelData.label
                                                color: Theme.text
                                                font.family: Theme.fBody
                                                font.pixelSize: 13
                                                elide: Text.ElideRight
                                            }
                                            Text {
                                                width: parent.width
                                                text: screen.themeColor(modelData.key)
                                                color: Theme.textDim
                                                font.family: Theme.fNum
                                                font.pixelSize: 12
                                                elide: Text.ElideRight
                                            }
                                        }
                                    }
                                }
                            }
                        }

                        Rectangle {
                            width: parent.width
                            height: 1
                            color: Theme.alpha(Theme.text, 0.08)
                        }

                        Row {
                            width: parent.width
                            height: 56
                            spacing: 12

                            Item {
                                width: 84
                                height: 48
                                anchors.verticalCenter: parent.verticalCenter
                                Rectangle {
                                    anchors.fill: parent
                                    radius: Theme.radiusSm
                                    color: Theme.panelDeep
                                    border.width: 1
                                    border.color: Theme.alpha(Theme.text, 0.18)
                                    clip: true
                                    Image {
                                        anchors.fill: parent
                                        anchors.margins: 2
                                        source: App.customTheme.background !== "" ? Theme.fileUrl(App.customTheme.background) : ""
                                        fillMode: Image.PreserveAspectCrop
                                        asynchronous: true
                                        cache: false
                                        visible: status === Image.Ready
                                    }
                                    DLIcon {
                                        anchors.centerIn: parent
                                        visible: App.customTheme.background === ""
                                        name: "diamond"
                                        size: 18
                                        tint: Theme.textMute
                                    }
                                }
                            }
                            Column {
                                width: parent.width - 84 - 12 - 130 - 96 - 36
                                anchors.verticalCenter: parent.verticalCenter
                                spacing: 2
                                Text {
                                    width: parent.width
                                    text: qsTr("Imagen de fondo")
                                    color: Theme.text
                                    font.family: Theme.fBody
                                    font.weight: Font.DemiBold
                                    font.pixelSize: 15
                                    elide: Text.ElideRight
                                }
                                Text {
                                    width: parent.width
                                    text: App.customTheme.background !== "" ? App.customTheme.background : qsTr("Sin imagen: se usa el fondo y el retrato del tema")
                                    color: Theme.textDim
                                    font.family: Theme.fBody
                                    font.pixelSize: 13
                                    elide: Text.ElideMiddle
                                }
                            }
                            DLButton {
                                anchors.verticalCenter: parent.verticalCenter
                                compact: true
                                icon: "palette"
                                text: qsTr("Elegir imagen")
                                onClicked: bgThemeDialog.open()
                            }
                            DLButton {
                                anchors.verticalCenter: parent.verticalCenter
                                compact: true
                                icon: "trash"
                                text: qsTr("Quitar")
                                enabled: App.customTheme.background !== ""
                                onClicked: App.setCustomThemeBackground("")
                            }
                        }

                        Column {
                            width: parent.width
                            spacing: 2
                            Text {
                                text: qsTr("Imágenes para los iconos")
                                color: Theme.text
                                font.family: Theme.fBody
                                font.weight: Font.DemiBold
                                font.pixelSize: 15
                            }
                            Text {
                                width: parent.width
                                elide: Text.ElideRight
                                text: qsTr("Reemplaza el icono que quieras por una imagen propia. Sin imagen se usa el icono original.")
                                color: Theme.textDim
                                font.family: Theme.fBody
                                font.pixelSize: 13
                            }
                        }

                        Grid {
                            id: iconGrid
                            width: parent.width
                            columns: 4
                            spacing: 8
                            Repeater {
                                model: screen.iconSlots
                                Rectangle {
                                    id: iconTile
                                    readonly property real labelW: Math.max(30, width - 168)
                                    width: Math.floor((iconGrid.width - iconGrid.spacing * (iconGrid.columns - 1)) / iconGrid.columns)
                                    height: 40
                                    radius: Theme.radiusSm
                                    color: Theme.alpha(Theme.panelDeep, 0.7)
                                    border.width: 1
                                    border.color: Theme.alpha(Theme.text, 0.12)
                                    Row {
                                        anchors.fill: parent
                                        anchors.leftMargin: 8
                                        anchors.rightMargin: 8
                                        spacing: 6
                                        DLIcon {
                                            name: modelData.key
                                            size: 20
                                            anchors.verticalCenter: parent.verticalCenter
                                        }
                                        Text {
                                            width: iconTile.labelW
                                            text: modelData.label
                                            color: Theme.text
                                            font.family: Theme.fBody
                                            font.pixelSize: 13
                                            elide: Text.ElideRight
                                            anchors.verticalCenter: parent.verticalCenter
                                        }
                                        DLButton {
                                            width: 94
                                            compact: true
                                            icon: "palette"
                                            text: qsTr("Elegir")
                                            anchors.verticalCenter: parent.verticalCenter
                                            onClicked: {
                                                iconThemeDialog.iconKey = modelData.key
                                                iconThemeDialog.open()
                                            }
                                        }
                                        Item {
                                            width: 20
                                            height: 20
                                            visible: screen.hasCustomIcon(modelData.key)
                                            anchors.verticalCenter: parent.verticalCenter
                                            DLIcon {
                                                anchors.centerIn: parent
                                                name: "close"
                                                size: 11
                                                tint: clearIconMouse.containsMouse ? Theme.highlight : Theme.textDim
                                            }
                                            MouseArea {
                                                id: clearIconMouse
                                                anchors.fill: parent
                                                hoverEnabled: true
                                                cursorShape: Qt.PointingHandCursor
                                                onClicked: App.setCustomThemeIcon(modelData.key, "")
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            }

            // ============================================== fila 0c: overlay en vivo
            DLEntrance {
                width: parent.width
                height: 440
                order: 2
                DLPanel {
                    width: parent.width
                    height: 440
                    title: qsTr("Overlay en vivo")
                    subtitle: qsTr("Héroe, equipo, enemigos y build recomendada durante la partida")
                    icon: "eye"

                    Column {
                        width: parent.width
                        spacing: 10

                        Item {
                            width: parent.width
                            height: 40

                            DLSwitch {
                                anchors.left: parent.left
                                anchors.verticalCenter: parent.verticalCenter
                                checked: App.overlayEnabled
                                onToggled: (value) => App.setOverlayEnabled(value)
                            }
                            Column {
                                anchors.left: parent.left
                                anchors.leftMargin: 58
                                anchors.right: overlayButtons.left
                                anchors.rightMargin: 12
                                anchors.verticalCenter: parent.verticalCenter
                                spacing: 2
                                Text {
                                    text: qsTr("Activar overlay en la partida")
                                    color: Theme.text
                                    font.family: Theme.fBody
                                    font.weight: Font.DemiBold
                                    font.pixelSize: 15
                                }
                                Text {
                                    width: parent.width
                                    text: qsTr("Ventana encima del juego, sin foco y con clics atravesados")
                                    color: Theme.textDim
                                    font.family: Theme.fBody
                                    font.pixelSize: 13
                                    elide: Text.ElideRight
                                }
                            }
                            Row {
                                id: overlayButtons
                                anchors.right: parent.right
                                anchors.verticalCenter: parent.verticalCenter
                                spacing: 10
                                DLButton {
                                    compact: true
                                    icon: "eye"
                                    text: App.overlayPreview ? qsTr("Cerrar vista previa") : qsTr("Vista previa")
                                    onClicked: App.toggleOverlayPreview()
                                }
                                DLButton {
                                    compact: true
                                    icon: "refresh"
                                    text: qsTr("Actualizar")
                                    enabled: App.overlayEnabled
                                    onClicked: App.refreshOverlay()
                                }
                            }
                        }

                        Text {
                            width: parent.width
                            text: App.overlayStatus
                            color: App.overlayEnabled ? Theme.accent : Theme.textDim
                            font.family: Theme.fBody
                            font.weight: Font.DemiBold
                            font.pixelSize: 13
                            elide: Text.ElideRight
                        }

                        Item {
                            width: parent.width
                            height: 40

                            DLSwitch {
                                anchors.left: parent.left
                                anchors.verticalCenter: parent.verticalCenter
                                checked: App.overlayEnabled && !App.overlayHidden
                                enabled: App.overlayEnabled
                                opacity: App.overlayEnabled ? 1 : 0.5
                                onToggled: (value) => App.setOverlayHidden(!value)
                            }
                            Column {
                                anchors.left: parent.left
                                anchors.leftMargin: 58
                                anchors.right: parent.right
                                anchors.verticalCenter: parent.verticalCenter
                                spacing: 2
                                Text {
                                    text: qsTr("Mostrar overlay en pantalla")
                                    color: Theme.text
                                    font.family: Theme.fBody
                                    font.weight: Font.DemiBold
                                    font.pixelSize: 15
                                }
                                Text {
                                    width: parent.width
                                    text: qsTr("Atajo global F8 (también en la bandeja del sistema)")
                                    color: Theme.textDim
                                    font.family: Theme.fBody
                                    font.pixelSize: 13
                                    elide: Text.ElideRight
                                }
                            }
                        }

                        Row {
                            width: parent.width
                            height: 34
                            spacing: 10
                            Text {
                                width: 92
                                anchors.verticalCenter: parent.verticalCenter
                                text: qsTr("Posición")
                                color: Theme.text
                                font.family: Theme.fBody
                                font.weight: Font.DemiBold
                                font.pixelSize: 14
                            }
                            DLSelect {
                                width: 190
                                anchors.verticalCenter: parent.verticalCenter
                                enabled: App.overlayEnabled
                                opacity: App.overlayEnabled ? 1 : 0.5
                                options: screen.cornerOptions
                                currentIndex: screen.cornerIndex
                                onActivated: (index) => App.setOverlayCorner(screen.cornerOptions[index].value)
                            }
                        }

                        Item {
                            width: parent.width
                            height: 40

                            DLSwitch {
                                anchors.left: parent.left
                                anchors.verticalCenter: parent.verticalCenter
                                checked: App.overlayScreenEnabled
                                onToggled: (value) => App.setOverlayScreenEnabled(value)
                            }
                            Column {
                                anchors.left: parent.left
                                anchors.leftMargin: 58
                                anchors.right: parent.right
                                anchors.verticalCenter: parent.verticalCenter
                                spacing: 2
                                Text {
                                    text: qsTr("Leer héroes automáticamente de la pantalla")
                                    color: Theme.text
                                    font.family: Theme.fBody
                                    font.weight: Font.DemiBold
                                    font.pixelSize: 15
                                }
                                Text {
                                    width: parent.width
                                    text: qsTr("Detecta tu héroe, tu equipo y los enemigos en la barra superior del HUD")
                                    color: Theme.textDim
                                    font.family: Theme.fBody
                                    font.pixelSize: 13
                                    elide: Text.ElideRight
                                }
                            }
                        }

                        Text {
                            width: parent.width
                            wrapMode: Text.WordWrap
                            text: App.overlayScreenStatus
                            color: App.overlayScreenEnabled ? Theme.accentSoft : Theme.textDim
                            font.family: Theme.fBody
                            font.weight: Font.DemiBold
                            font.pixelSize: 13
                        }

                        Text {
                            width: parent.width
                            wrapMode: Text.WordWrap
                            text: App.overlayLogDetected
                                ? qsTr("Registro del juego detectado (opcional): ") + App.overlayLogHint
                                : qsTr("Registro del juego no encontrado (opcional). Para mejorar la build, agrega -condebug en Steam: Deadlock → Propiedades → Opciones de lanzamiento → agrega -condebug. Ruta esperada: ") + App.overlayLogHint
                            color: App.overlayLogDetected ? Theme.textDim : Theme.gold
                            font.family: Theme.fBody
                            font.pixelSize: 12
                            lineHeight: 1.15
                        }

                        Text {
                            width: parent.width
                            wrapMode: Text.WordWrap
                            text: qsTr("No lee memoria, no inyecta código y no envía entradas. La lectura de pantalla captura solo la barra superior del HUD cada ~2 s y compara los retratos con el catálogo local; esa imagen no sale de tu equipo. El registro (-condebug) y los datos públicos de deadlock-api.com son opcionales. En pantalla completa exclusiva puede no verse: usa ventana sin bordes. No hay garantía oficial de Valve.")
                            color: Theme.textMute
                            font.family: Theme.fBody
                            font.pixelSize: 12
                            lineHeight: 1.15
                        }
                    }
                }
            }

            // ============================================== fila 1: cuenta + apariencia
            DLEntrance {
                width: parent.width
                height: 376
                order: 1
            Row {
                width: parent.width
                height: 376
                spacing: 14

                DLPanel {
                    width: Math.round((parent.width - 14) * 0.54)
                    height: 376
                    title: qsTr("Cuenta")
                    icon: "user"

                    Column {
                        width: parent.width
                        spacing: 8

                        Row {
                            width: parent.width
                            spacing: 12

                            Item {
                                visible: App.profileAvatar !== ""
                                width: visible ? 52 : 0
                                height: 52
                                DLSurface {
                                    anchors.fill: parent
                                    corner: 10
                                    fillTop: Theme.panelDeep
                                    fillBottom: Theme.panelDeep
                                    line: Theme.accent
                                    showAccent: false
                                }
                                Image {
                                    anchors.fill: parent
                                    anchors.margins: 3
                                    source: App.profileAvatar
                                    sourceSize.width: 104
                                    sourceSize.height: 104
                                    fillMode: Image.PreserveAspectCrop
                                    asynchronous: true
                                    cache: false
                                    smooth: true
                                    visible: status === Image.Ready
                                }
                                Rectangle {
                                    anchors.left: parent.left
                                    anchors.right: parent.right
                                    anchors.bottom: parent.bottom
                                    height: 2
                                    color: Theme.accent
                                    opacity: 0.85
                                }
                            }
                            Column {
                                anchors.verticalCenter: parent.verticalCenter
                                width: parent.width - (App.profileAvatar !== "" ? 64 : 0)
                                spacing: 2
                                Text {
                                    width: parent.width
                                    text: App.profileName !== "" ? App.profileName : qsTr("Jugador")
                                    color: Theme.text
                                    font.family: Theme.fDisplay
                                    font.pixelSize: 21
                                    font.letterSpacing: 0.8
                                    elide: Text.ElideRight
                                }
                                Text {
                                    width: parent.width
                                    text: qsTr("Jugador activo: ") + App.playerHandle
                                    color: Theme.textDim
                                    font.family: Theme.fBody
                                    font.pixelSize: 14
                                    elide: Text.ElideRight
                                }
                                DLButton {
                                    visible: App.viewingOther
                                    compact: true
                                    icon: "chevron-left"
                                    text: qsTr("Volver a mi perfil")
                                    onClicked: App.backToMe()
                                }
                            }
                        }
                        DLTextField {
                            id: playerField
                            width: parent.width
                            height: 40
                            placeholder: qsTr("ID, SteamID64, [U:1:N] o URL de Steam")
                            onAccepted: App.savePlayer(playerField.text)
                        }
                        Row {
                            spacing: 10
                            DLButton {
                                text: App.syncing ? qsTr("Guardando…") : qsTr("Guardar y sincronizar")
                                icon: "check"
                                kind: "primary"
                                enabled: !App.syncing
                                busy: App.syncing
                                onClicked: App.savePlayer(playerField.text)
                            }
                            DLButton {
                                text: qsTr("Sincronizar ahora")
                                icon: "refresh"
                                enabled: !App.syncing
                                busy: App.syncing
                                onClicked: App.syncNow()
                            }
                        }
                        Item { width: 1; height: 2 }
                        Row {
                            width: parent.width
                            height: 46
                            spacing: 12
                            DLSwitch {
                                anchors.verticalCenter: parent.verticalCenter
                                checked: App.watchEnabled
                                onToggled: (value) => App.setWatchEnabled(value)
                            }
                            Column {
                                width: parent.width - 46 - 132 - 24
                                anchors.verticalCenter: parent.verticalCenter
                                spacing: 2
                                Text {
                                    text: qsTr("Sincronización automática")
                                    color: Theme.text
                                    font.family: Theme.fBody
                                    font.weight: Font.DemiBold
                                    font.pixelSize: 15
                                }
                                Text {
                                    width: parent.width
                                    text: qsTr("Consulta la API cada cierto tiempo y avisa de partidas nuevas")
                                    color: Theme.textDim
                                    font.family: Theme.fBody
                                    font.pixelSize: 13
                                    elide: Text.ElideRight
                                }
                            }
                            DLSelect {
                                anchors.verticalCenter: parent.verticalCenter
                                width: 120
                                enabled: App.watchEnabled
                                opacity: App.watchEnabled ? 1 : 0.45
                                options: screen.intervalOptions
                                currentIndex: screen.intervalIndex
                                onActivated: (index) => App.setWatchInterval(screen.intervalOptions[index].value)
                            }
                        }
                    }
                }

                DLPanel {
                    width: parent.width - Math.round((parent.width - 14) * 0.54) - 14
                    height: 376
                    title: qsTr("Apariencia y rendimiento")
                    icon: "motion"

                    Column {
                        width: parent.width
                        spacing: 14

                        Row {
                            width: parent.width
                            spacing: 12
                            DLSwitch {
                                anchors.verticalCenter: parent.verticalCenter
                                checked: App.reduceMotion
                                onToggled: (value) => App.setReduceMotion(value)
                            }
                            Column {
                                width: parent.width - 58
                                spacing: 2
                                Text {
                                    text: qsTr("Reducir movimiento")
                                    color: Theme.text
                                    font.family: Theme.fBody
                                    font.weight: Font.DemiBold
                                    font.pixelSize: 15
                                }
                                Text {
                                    width: parent.width
                                    wrapMode: Text.WordWrap
                                    text: qsTr("Desactiva animaciones, dibujo progresivo y el pulso de la racha")
                                    color: Theme.textDim
                                    font.family: Theme.fBody
                                    font.pixelSize: 13
                                }
                            }
                        }
                        Row {
                            width: parent.width
                            spacing: 12
                            DLSwitch {
                                anchors.verticalCenter: parent.verticalCenter
                                checked: App.performanceMode
                                onToggled: (value) => App.setPerformanceMode(value)
                            }
                            Column {
                                width: parent.width - 58
                                spacing: 2
                                Text {
                                    text: qsTr("Modo rendimiento")
                                    color: Theme.text
                                    font.family: Theme.fBody
                                    font.weight: Font.DemiBold
                                    font.pixelSize: 15
                                }
                                Text {
                                    width: parent.width
                                    wrapMode: Text.WordWrap
                                    text: qsTr("Sin grano, viñeta, brillos ni animaciones")
                                    color: Theme.textDim
                                    font.family: Theme.fBody
                                    font.pixelSize: 13
                                }
                            }
                        }
                        Row {
                            width: parent.width
                            spacing: 12
                            DLSwitch {
                                anchors.verticalCenter: parent.verticalCenter
                                checked: App.compactMode
                                onToggled: (value) => App.setCompactMode(value)
                            }
                            Column {
                                width: parent.width - 58
                                spacing: 2
                                Text {
                                    text: qsTr("Vista compacta")
                                    color: Theme.text
                                    font.family: Theme.fBody
                                    font.weight: Font.DemiBold
                                    font.pixelSize: 15
                                }
                                Text {
                                    width: parent.width
                                    wrapMode: Text.WordWrap
                                    text: qsTr("Controles, filas y menú más pequeños para ver más partidas")
                                    color: Theme.textDim
                                    font.family: Theme.fBody
                                    font.pixelSize: 13
                                }
                            }
                        }
                        Item {
                            width: parent.width
                            height: 1
                            Rectangle { anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top; height: 1; color: Theme.alpha(Theme.text, 0.08) }
                        }
                        Row {
                            width: parent.width
                            height: 46
                            spacing: 12
                            DLIcon {
                                name: "globe"
                                size: 18
                                tint: Theme.accent
                                anchors.verticalCenter: parent.verticalCenter
                            }
                            Column {
                                anchors.verticalCenter: parent.verticalCenter
                                width: parent.width - 30 - 168 - 42
                                spacing: 1
                                Text {
                                    text: qsTr("Idioma")
                                    color: Theme.text
                                    font.family: Theme.fBody
                                    font.weight: Font.DemiBold
                                    font.pixelSize: 15
                                }
                                Text {
                                    width: parent.width
                                    text: qsTr("Interfaz en inglés o español")
                                    color: Theme.textDim
                                    font.family: Theme.fBody
                                    font.pixelSize: 13
                                    elide: Text.ElideRight
                                }
                            }
                            Item { width: 1; height: 1 }
                            DLSelect {
                                width: 168
                                anchors.verticalCenter: parent.verticalCenter
                                options: [{ code: "en", label: "English" }, { code: "es", label: "Español" }]
                                currentIndex: App.language === "es" ? 1 : 0
                                onActivated: function(index) { App.setLanguage(options[index].code) }
                            }
                        }
                    }
                }
            }
            }

            // ============================================== fila 1b: sonido
            DLEntrance {
                width: parent.width
                height: 148
                order: 4
            DLPanel {
                width: parent.width
                height: 148
                title: qsTr("Sonido")
                subtitle: qsTr("Efectos de la interfaz con los sonidos oficiales de Deadlock")
                icon: "volume"

                Row {
                    width: parent.width
                    height: 40
                    spacing: 14

                    DLSwitch {
                        anchors.verticalCenter: parent.verticalCenter
                        checked: !Audio.muted
                        onToggled: (value) => Audio.setMuted(!value)
                    }
                    Column {
                        width: 330
                        anchors.verticalCenter: parent.verticalCenter
                        spacing: 1
                        Text {
                            text: Audio.muted ? qsTr("Sonidos silenciados") : qsTr("Sonidos activados")
                            color: Theme.text
                            font.family: Theme.fBody
                            font.weight: Font.DemiBold
                            font.pixelSize: 15
                        }
                        Text {
                            width: parent.width
                            text: qsTr("Se calla en segundo plano y durante una partida")
                            color: Theme.textDim
                            font.family: Theme.fBody
                            font.pixelSize: 13
                            elide: Text.ElideRight
                        }
                    }
                    Item { width: 1; height: 1 }
                    DLIcon {
                        name: Audio.muted ? "volume-off" : "volume"
                        size: 18
                        tint: Audio.muted ? Theme.textMute : Theme.accent
                        anchors.verticalCenter: parent.verticalCenter
                    }
                    DLSlider {
                        width: 240
                        anchors.verticalCenter: parent.verticalCenter
                        enabled: !Audio.muted
                        opacity: Audio.muted ? 0.4 : 1
                        value: Audio.volume
                        onMoved: (v) => Audio.setVolume(Math.round(v))
                    }
                    Text {
                        width: 52
                        horizontalAlignment: Text.AlignRight
                        text: Audio.volume + "%"
                        color: Theme.text
                        font.family: Theme.fNum
                        font.weight: Font.DemiBold
                        font.pixelSize: 16
                        anchors.verticalCenter: parent.verticalCenter
                    }
                    DLButton {
                        anchors.verticalCenter: parent.verticalCenter
                        compact: true
                        icon: "play"
                        text: qsTr("Probar")
                        enabled: !Audio.muted
                        opacity: Audio.muted ? 0.45 : 1
                        onClicked: Audio.preview()
                    }
                }
            }
            }

            // ============================================== fila 2: datos + acerca de
            DLEntrance {
                width: parent.width
                height: 250
                order: 2
            Row {
                width: parent.width
                height: 250
                spacing: 14

                DLPanel {
                    width: Math.round((parent.width - 14) * 0.54)
                    height: 250
                    title: qsTr("Datos")
                    icon: "folder"

                    Column {
                        width: parent.width
                        spacing: 8

                        Text {
                            width: parent.width
                            text: qsTr("Base de datos: ") + App.dbPathText
                            color: Theme.textDim
                            font.family: Theme.fBody
                            font.pixelSize: 13
                            elide: Text.ElideMiddle
                        }
                        Row {
                            width: parent.width
                            height: 34
                            spacing: 10
                            Text {
                                anchors.verticalCenter: parent.verticalCenter
                                text: qsTr("Caché de API: ") + Settings.cacheText
                                color: Theme.text
                                font.family: Theme.fBody
                                font.pixelSize: 13
                            }
                            DLButton {
                                anchors.verticalCenter: parent.verticalCenter
                                compact: true
                                icon: "trash"
                                text: qsTr("Borrar caché")
                                onClicked: Settings.clearCache()
                            }
                        }
                        Row {
                            width: parent.width
                            height: 34
                            spacing: 10
                            Text {
                                anchors.verticalCenter: parent.verticalCenter
                                width: parent.width - 118
                                text: qsTr("Carpeta de exportación: ") + Settings.exportsPath
                                color: Theme.textDim
                                font.family: Theme.fBody
                                font.pixelSize: 13
                                elide: Text.ElideMiddle
                            }
                            DLButton {
                                anchors.verticalCenter: parent.verticalCenter
                                compact: true
                                icon: "folder"
                                text: qsTr("Abrir")
                                onClicked: Settings.openExportsFolder()
                            }
                        }
                        Row {
                            spacing: 10
                            DLButton {
                                compact: true
                                icon: "download"
                                text: qsTr("Exportar CSV")
                                enabled: !Settings.busy
                                onClicked: Settings.exportCsv()
                            }
                            DLButton {
                                compact: true
                                icon: "download"
                                text: qsTr("Exportar JSON")
                                enabled: !Settings.busy
                                onClicked: Settings.exportJson()
                            }
                            DLLoading {
                                visible: Settings.busy
                                anchors.verticalCenter: parent.verticalCenter
                                running: Settings.busy
                                label: qsTr("Exportando…")
                                markSize: 18
                                fontSize: 13
                            }
                        }
                    }
                }

                DLPanel {
                    width: parent.width - Math.round((parent.width - 14) * 0.54) - 14
                    height: 250
                    title: qsTr("Acerca de")
                    icon: "info"

                    Column {
                        width: parent.width
                        spacing: 7
                        Text {
                            text: "Deadlock Tracker  v" + App.appVersion
                            color: Theme.text
                            font.family: Theme.fDisplay
                            font.pixelSize: 16
                            font.letterSpacing: 1.2
                        }
                        DLOrnament { width: 130; height: 10; tint: Theme.brass }
                        Text {
                            width: parent.width
                            wrapMode: Text.WordWrap
                            text: qsTr("Datos de la API comunitaria deadlock-api.com, guardados en una base SQLite local.")
                            color: Theme.textDim
                            font.family: Theme.fBody
                            font.pixelSize: 13
                            lineHeight: 1.2
                        }
                        Text {
                            width: parent.width
                            wrapMode: Text.WordWrap
                            text: qsTr("Proyecto fan, no afiliado a Valve. Deadlock y sus personajes son propiedad de Valve Corporation.")
                            color: Theme.textDim
                            font.family: Theme.fBody
                            font.pixelSize: 13
                            lineHeight: 1.2
                        }
                        Text {
                            width: parent.width
                            wrapMode: Text.WordWrap
                            text: qsTr("Retratos de héroes: renders comunitarios incluidos en el proyecto. Tipografías: Marcellus SC y Barlow (SIL Open Font License).")
                            color: Theme.textMute
                            font.family: Theme.fBody
                            font.pixelSize: 13
                            lineHeight: 1.2
                        }
                    }
                }
            }
            }

            // ============================================== fila 3: sistema + actualizaciones y diagnostico
            DLEntrance {
                width: parent.width
                height: 238
                order: 3
            Row {
                width: parent.width
                height: 238
                spacing: 14

                DLPanel {
                    width: Math.round((parent.width - 14) * 0.54)
                    height: 238
                    title: qsTr("Ventana y sistema")
                    icon: "globe"

                    Column {
                        width: parent.width
                        spacing: 8

                        Row {
                            width: parent.width
                            height: 40
                            spacing: 12
                            DLSwitch {
                                anchors.verticalCenter: parent.verticalCenter
                                checked: App.closeToTray
                                enabled: App.trayAvailable
                                opacity: App.trayAvailable ? 1 : 0.45
                                onToggled: (value) => App.setCloseToTray(value)
                            }
                            Column {
                                width: parent.width - 58
                                anchors.verticalCenter: parent.verticalCenter
                                spacing: 1
                                Text {
                                    text: qsTr("Cerrar a la bandeja")
                                    color: Theme.text
                                    font.family: Theme.fBody
                                    font.weight: Font.DemiBold
                                    font.pixelSize: 15
                                }
                                Text {
                                    width: parent.width
                                    text: App.trayAvailable
                                        ? qsTr("Al cerrar, la app sigue en la bandeja del sistema")
                                        : qsTr("Bandeja del sistema no disponible en esta sesión")
                                    color: Theme.textDim
                                    font.family: Theme.fBody
                                    font.pixelSize: 13
                                    elide: Text.ElideRight
                                }
                            }
                        }
                        Row {
                            width: parent.width
                            height: 40
                            spacing: 12
                            DLSwitch {
                                anchors.verticalCenter: parent.verticalCenter
                                checked: App.notifyNewMatches
                                enabled: App.trayAvailable
                                opacity: App.trayAvailable ? 1 : 0.45
                                onToggled: (value) => App.setNotifyNewMatches(value)
                            }
                            Column {
                                width: parent.width - 58
                                anchors.verticalCenter: parent.verticalCenter
                                spacing: 1
                                Text {
                                    text: qsTr("Avisar de partidas nuevas")
                                    color: Theme.text
                                    font.family: Theme.fBody
                                    font.weight: Font.DemiBold
                                    font.pixelSize: 15
                                }
                                Text {
                                    width: parent.width
                                    text: qsTr("Notificación de Windows cuando llegan partidas nuevas")
                                    color: Theme.textDim
                                    font.family: Theme.fBody
                                    font.pixelSize: 13
                                    elide: Text.ElideRight
                                }
                            }
                        }
                        Row {
                            width: parent.width
                            height: 40
                            spacing: 12
                            DLSwitch {
                                anchors.verticalCenter: parent.verticalCenter
                                checked: App.autostartEnabled
                                onToggled: (value) => App.setAutostart(value)
                            }
                            Column {
                                width: parent.width - 58
                                anchors.verticalCenter: parent.verticalCenter
                                spacing: 1
                                Text {
                                    text: qsTr("Iniciar con Windows")
                                    color: Theme.text
                                    font.family: Theme.fBody
                                    font.weight: Font.DemiBold
                                    font.pixelSize: 15
                                }
                                Text {
                                    width: parent.width
                                    text: qsTr("Abre Deadlock Tracker al iniciar sesión")
                                    color: Theme.textDim
                                    font.family: Theme.fBody
                                    font.pixelSize: 13
                                    elide: Text.ElideRight
                                }
                            }
                        }
                    }
                }

                DLPanel {
                    width: parent.width - Math.round((parent.width - 14) * 0.54) - 14
                    height: 238
                    title: qsTr("Actualizaciones y diagnóstico")
                    icon: "download"

                    Column {
                        width: parent.width
                        spacing: 8

                        Text {
                            width: parent.width
                            text: App.updateMessage
                            color: App.updateAvailable ? Theme.winLight : Theme.textDim
                            font.family: Theme.fBody
                            font.pixelSize: 14
                            elide: Text.ElideRight
                        }
                        Row {
                            width: parent.width
                            height: 34
                            spacing: 10
                            DLButton {
                                compact: true
                                icon: "refresh"
                                text: qsTr("Buscar actualización")
                                enabled: !App.updateChecking
                                busy: App.updateChecking
                                onClicked: App.checkForUpdate()
                            }
                            DLButton {
                                compact: true
                                visible: App.updateAvailable
                                kind: "primary"
                                icon: "download"
                                text: qsTr("Descargar")
                                onClicked: App.openUpdateUrl()
                            }
                        }
                        Row {
                            width: parent.width
                            height: 34
                            spacing: 10
                            DLButton {
                                compact: true
                                icon: "info"
                                text: qsTr("Copiar diagnóstico")
                                onClicked: Settings.copyDiagnostics()
                            }
                            DLButton {
                                compact: true
                                icon: "folder"
                                text: qsTr("Abrir logs")
                                onClicked: Settings.openLogsFolder()
                            }
                        }
                        Row {
                            width: parent.width
                            height: 34
                            spacing: 10
                            DLButton {
                                compact: true
                                icon: "trash"
                                text: qsTr("Limpiar caché antigua")
                                onClicked: Settings.pruneCache()
                            }
                        }
                    }
                }
            }
            }

            // ============================================== fila nueva: metas, privacidad e importacion
            DLEntrance {
                width: parent.width
                height: 360
                order: 6
            Row {
                width: parent.width
                height: 360
                spacing: 14

                DLPanel {
                    width: Math.round((parent.width - 14) * 0.54)
                    height: 360
                    title: qsTr("Metas y privacidad")
                    icon: "shield"

                    Column {
                        width: parent.width
                        spacing: 12

                        Row {
                            width: parent.width
                            spacing: 8
                            Text {
                                width: 190
                                text: qsTr("Meta semanal de partidas")
                                color: Theme.text
                                font.family: Theme.fBody
                                font.weight: Font.DemiBold
                                font.pixelSize: 14
                                anchors.verticalCenter: parent.verticalCenter
                            }
                            DLButton { compact: true; text: "−"; onClicked: App.setWeeklyGoals(App.weeklyGamesGoal - 1, App.weeklyWinsGoal) }
                            Text {
                                width: 28
                                horizontalAlignment: Text.AlignHCenter
                                text: String(App.weeklyGamesGoal)
                                color: Theme.accent
                                font.family: Theme.fNum
                                font.weight: Font.Bold
                                font.pixelSize: 18
                                anchors.verticalCenter: parent.verticalCenter
                            }
                            DLButton { compact: true; text: "+"; onClicked: App.setWeeklyGoals(App.weeklyGamesGoal + 1, App.weeklyWinsGoal) }
                        }
                        Row {
                            width: parent.width
                            spacing: 8
                            Text {
                                width: 190
                                text: qsTr("Meta semanal de victorias")
                                color: Theme.text
                                font.family: Theme.fBody
                                font.weight: Font.DemiBold
                                font.pixelSize: 14
                                anchors.verticalCenter: parent.verticalCenter
                            }
                            DLButton { compact: true; text: "−"; onClicked: App.setWeeklyGoals(App.weeklyGamesGoal, App.weeklyWinsGoal - 1) }
                            Text {
                                width: 28
                                horizontalAlignment: Text.AlignHCenter
                                text: String(App.weeklyWinsGoal)
                                color: Theme.accent
                                font.family: Theme.fNum
                                font.weight: Font.Bold
                                font.pixelSize: 18
                                anchors.verticalCenter: parent.verticalCenter
                            }
                            DLButton { compact: true; text: "+"; onClicked: App.setWeeklyGoals(App.weeklyGamesGoal, App.weeklyWinsGoal + 1) }
                        }
                        Row {
                            width: parent.width
                            spacing: 12
                            DLSwitch { anchors.verticalCenter: parent.verticalCenter; checked: App.privacyMode; onToggled: (value) => App.setPrivacyMode(value) }
                            Text {
                                width: parent.width - 58
                                wrapMode: Text.WordWrap
                                text: qsTr("Modo privacidad: oculta nombres y avatares en capturas")
                                color: Theme.textDim
                                font.family: Theme.fBody
                                font.pixelSize: 13
                                anchors.verticalCenter: parent.verticalCenter
                            }
                        }
                        Row {
                            width: parent.width
                            spacing: 12
                            DLSwitch { anchors.verticalCenter: parent.verticalCenter; checked: App.miniMode; onToggled: (value) => App.setMiniMode(value) }
                            Text {
                                width: parent.width - 58
                                wrapMode: Text.WordWrap
                                text: qsTr("Ventana mini siempre encima (Ctrl+M)")
                                color: Theme.textDim
                                font.family: Theme.fBody
                                font.pixelSize: 13
                                anchors.verticalCenter: parent.verticalCenter
                            }
                        }
                        Row {
                            width: parent.width
                            spacing: 12
                            DLSwitch { anchors.verticalCenter: parent.verticalCenter; checked: App.autoUpdateCheck; onToggled: (value) => App.setAutoUpdateCheck(value) }
                            Text {
                                width: parent.width - 58
                                wrapMode: Text.WordWrap
                                text: qsTr("Avisar de versiones nuevas al arrancar")
                                color: Theme.textDim
                                font.family: Theme.fBody
                                font.pixelSize: 13
                                anchors.verticalCenter: parent.verticalCenter
                            }
                        }
                    }
                }

                DLPanel {
                    width: parent.width - Math.round((parent.width - 14) * 0.54) - 14
                    height: 360
                    title: qsTr("Importar, exportar y tema")
                    icon: "folder"

                    Column {
                        width: parent.width
                        spacing: 10
                        Row {
                            spacing: 10
                            DLButton { compact: true; icon: "download"; text: qsTr("Importar partidas (JSON/CSV)"); onClicked: importMatchesDialog.open() }
                        }
                        Row {
                            spacing: 10
                            DLButton { compact: true; icon: "trends"; text: qsTr("Exportar perfil web (HTML)"); onClicked: Settings.exportProfileHtml() }
                        }
                        Row {
                            spacing: 10
                            DLButton { compact: true; icon: "palette"; text: qsTr("Importar tema (JSON)"); onClicked: importThemeDialog.open() }
                            DLButton { compact: true; icon: "diamond"; text: qsTr("Exportar tema (JSON)"); onClicked: exportThemeDialog.open() }
                        }
                        Text {
                            width: parent.width
                            wrapMode: Text.WordWrap
                            text: qsTr("El tema personalizado se aplica al importarlo. La importación de partidas acepta los archivos exportados por la app o una lista JSON.")
                            color: Theme.textDim
                            font.family: Theme.fBody
                            font.pixelSize: 13
                        }
                    }
                }
            }
            }

            // ============================================== fila nueva: copias de seguridad
            DLEntrance {
                width: parent.width
                height: 246
                order: 7
            DLPanel {
                width: parent.width
                height: 246
                title: qsTr("Copias de seguridad")
                subtitle: qsTr("copia completa de la base local, con notas, objetos y amigos")
                icon: "database"

                Column {
                    width: parent.width
                    spacing: 7
                    Row {
                        width: parent.width
                        height: 40
                        spacing: 10
                        Rectangle {
                            width: 36; height: 36
                            radius: Theme.radius
                            color: Theme.alpha(Theme.accent, 0.14)
                            border.width: 1
                            border.color: Theme.alpha(Theme.accent, 0.45)
                            DLIcon {
                                anchors.centerIn: parent
                                name: "database"
                                size: 18
                                tint: Theme.accent
                            }
                        }
                        Column {
                            width: parent.width - 36 - backupCreateBtn.width - 34
                            anchors.verticalCenter: parent.verticalCenter
                            spacing: 0
                            Text {
                                text: qsTr("Copias guardadas: ") + ((Settings.backups || []).length)
                                color: Theme.text
                                font.family: Theme.fBody
                                font.weight: Font.DemiBold
                                font.pixelSize: 14
                            }
                            Text {
                                width: parent.width
                                elide: Text.ElideRight
                                text: qsTr("Se guardan las 5 más recientes. Al restaurar se crea una copia previa automática.")
                                color: Theme.textDim
                                font.family: Theme.fBody
                                font.pixelSize: 12
                            }
                        }
                        DLButton {
                            id: backupCreateBtn
                            compact: true
                            icon: "download"
                            text: qsTr("Crear copia de seguridad")
                            enabled: !Settings.backupBusy
                            busy: Settings.backupBusy
                            onClicked: Settings.createBackup()
                        }
                    }
                    Repeater {
                        model: (Settings.backups || []).slice(0, 2)
                        Item {
                            width: parent.width
                            height: 34
                            readonly property bool latest: index === 0
                            Rectangle {
                                anchors.fill: parent
                                radius: Theme.radiusSm
                                color: parent.latest ? Theme.alpha(Theme.accent, 0.09) : "transparent"
                                border.width: 1
                                border.color: parent.latest ? Theme.alpha(Theme.accent, 0.45) : Theme.alpha(Theme.text, 0.06)
                            }
                            Row {
                                anchors.fill: parent
                                anchors.leftMargin: 8
                                anchors.rightMargin: 4
                                spacing: 8
                                DLIcon {
                                    anchors.verticalCenter: parent.verticalCenter
                                    name: parent.parent.latest ? "check" : "database"
                                    size: 15
                                    tint: parent.parent.latest ? Theme.winLight : Theme.accent
                                }
                                Text {
                                    width: 290
                                    anchors.verticalCenter: parent.verticalCenter
                                    text: modelData.name
                                    color: parent.parent.latest ? Theme.highlight : Theme.text
                                    font.family: Theme.fNum
                                    font.pixelSize: 14
                                    elide: Text.ElideRight
                                }
                                Text {
                                    width: 80
                                    anchors.verticalCenter: parent.verticalCenter
                                    text: modelData.sizeText
                                    color: Theme.textDim
                                    font.family: Theme.fBody
                                    font.pixelSize: 13
                                }
                                Text {
                                    width: 132
                                    anchors.verticalCenter: parent.verticalCenter
                                    text: modelData.createdText
                                    color: Theme.textDim
                                    font.family: Theme.fBody
                                    font.pixelSize: 13
                                }
                                DLButton {
                                    compact: true
                                    icon: "restore"
                                    text: qsTr("Restaurar")
                                    enabled: !Settings.backupBusy
                                    onClicked: Settings.restoreBackup(modelData.path)
                                }
                                DLButton {
                                    compact: true
                                    icon: "trash"
                                    text: qsTr("Borrar")
                                    enabled: !Settings.backupBusy
                                    onClicked: Settings.deleteBackup(modelData.path)
                                }
                            }
                        }
                    }
                    Row {
                        visible: (Settings.backups || []).length === 0
                        width: parent.width
                        spacing: 8
                        DLIcon { name: "info"; size: 14; tint: Theme.textMute; anchors.verticalCenter: parent.verticalCenter }
                        Text {
                            anchors.verticalCenter: parent.verticalCenter
                            text: qsTr("Aún no hay copias de seguridad.")
                            color: Theme.textDim
                            font.family: Theme.fBody
                            font.pixelSize: 14
                        }
                    }
                }
            }
            }
        }
    }
}
