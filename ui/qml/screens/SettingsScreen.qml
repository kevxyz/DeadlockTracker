import QtQuick
import Deadlock 1.0
import "../theme"
import "../components"

// Pantalla 6: Ajustes. Cuenta, apariencia/rendimiento, datos y acerca de.
Item {
    id: screen
    property int screenIndex: 5
    Component.onCompleted: Settings.refresh()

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
        "rem": qsTr("Sueño lavanda y luz de vela"),
        "infernus": qsTr("Brasas y humo"),
        "haze": qsTr("Humo violeta"),
        "wraith": qsTr("Espectro dorado"),
        "seven": qsTr("Tormenta eléctrica"),
        "yamato": qsTr("Tinta y carmesí"),
        "kelvin": qsTr("Hielo y escarcha"),
        "dynamo": qsTr("Polvo de estrellas"),
        "ivy": qsTr("Jade y piedra"),
        "lady-geist": qsTr("Sangre y fantasma"),
        "holliday": qsTr("Atardecer y pólvora")
    })
    readonly property var themeCards: {
        var list = Theme.themeList()
        var out = []
        for (var i = 0; i < list.length; i++) {
            var t = list[i]
            out.push({
                id: t.id, name: t.name, mood: themeMoods[t.id] || "",
                emblem: t.emblem, heroSource: Theme.assetRoot + "themes/heroes/" + t.hero + ".webp",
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
        kicker: "Deadlock Tracker"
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
                height: 442
                order: 0
            DLPanel {
                width: parent.width
                height: 442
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
                            selected: App.theme === modelData.id
                            onPicked: (id) => App.setTheme(id)
                        }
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
        }
    }
}
