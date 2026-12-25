import QtQuick
import Deadlock 1.0
import QtQuick.Window
import "theme"
import "components"

// Ventana sin marco con barra propia, navegacion lateral y pantallas cargadas de forma asincrona.
Window {
    id: root
    visible: true
    // minimizar/maximizar/cerrar en la barra de tareas y menu del sistema de Windows
    flags: Qt.Window | Qt.FramelessWindowHint | Qt.WindowSystemMenuHint | Qt.WindowMinMaxButtonsHint
        | (App.miniMode ? Qt.WindowStaysOnTopHint : 0)
    color: Theme.bg0
    title: "Deadlock Ledger"
    width: App.miniMode ? 460 : App.windowWidth
    height: App.miniMode ? 190 : App.windowHeight
    minimumWidth: App.miniMode ? 380 : 1100
    minimumHeight: App.miniMode ? 150 : 720
    x: App.windowX >= 0 ? App.windowX : Math.round((Screen.desktopAvailableWidth - width) / 2)
    y: App.windowY >= 0 ? App.windowY : Math.round((Screen.desktopAvailableHeight - height) / 2)

    property rect normalRect: Qt.rect(0, 0, 1440, 900)
    property bool showFps: false
    property bool forceQuit: false
    property bool booted: false
    property bool minBootPassed: false
    readonly property bool isMaximized: visibility === Window.Maximized

    readonly property var screens: [
        "screens/DashboardScreen.qml", "screens/HistoryScreen.qml",
        "screens/HeroesScreen.qml", "screens/TrendsScreen.qml",
        "screens/FriendsScreen.qml", "screens/PatchesScreen.qml", "screens/SettingsScreen.qml"
    ]
    readonly property var sectionTitles: [
        qsTr("Resumen"), qsTr("Historial"), qsTr("Héroes"), qsTr("Tendencias"),
        qsTr("Amigos"), qsTr("Parches"), qsTr("Ajustes")
    ]

    // tokens de movimiento/efectos enlazados al estado de la app
    Binding { target: Theme; property: "reduceMotion"; value: App.reduceMotion }
    Binding { target: Theme; property: "compact"; value: App.compactMode }
    Binding { target: Theme; property: "performanceMode"; value: App.performanceMode }
    Binding { target: Theme; property: "suspended"; value: !root.visible || root.visibility === Window.Minimized }

    function toggleMaximize() {
        if (root.visibility === Window.Maximized) {
            // restaurar exactamente el tamano/posicion previos a maximizar
            root.visibility = Window.Windowed
            var r = root.normalRect
            if (r.width >= root.minimumWidth && r.height >= root.minimumHeight) {
                root.x = r.x
                root.y = r.y
                root.width = r.width
                root.height = r.height
            }
        } else {
            root.syncNormalRect()
            root.visibility = Window.Maximized
        }
    }
    function syncNormalRect() {
        if (App.miniMode) return
        if (root.visibility === Window.Windowed && root.width > 0 && root.height > 0)
            root.normalRect = Qt.rect(root.x, root.y, root.width, root.height)
    }
    function applyThemeNow() {
        if (App.theme === "custom" && App.customTheme && App.customTheme.colors)
            Theme.applyCustomTheme(App.customTheme.colors)
        else
            Theme.applyTheme(App.theme)
    }
    function restoreFromMini() {
        var r = root.normalRect
        root.x = r.x; root.y = r.y; root.width = r.width; root.height = r.height
    }
    function showScreen(index) {
        var url = root.screens[index]
        if (!url) return
        page.x = 0
        page.opacity = 1
        // Se carga bajo demanda: solo se compila el QML de la pantalla visible.
        page.setSource(url, {})
    }

    onXChanged: syncNormalRect()
    onYChanged: syncNormalRect()
    onWidthChanged: syncNormalRect()
    onHeightChanged: syncNormalRect()
    onActiveChanged: {
        if (root.active) {
            App.onWindowActive()
            if (!root.booted) Audio.play("loading")
        }
        Audio.setSuspended(!root.active || root.visibility === Window.Minimized)
    }
    onVisibilityChanged: Audio.setSuspended(!root.active || root.visibility === Window.Minimized)

    Component.onCompleted: {
        root.applyThemeNow()
        root.normalRect = Qt.rect(
            App.windowX >= 0 ? App.windowX : root.x,
            App.windowY >= 0 ? App.windowY : root.y,
            App.windowWidth, App.windowHeight)
        if (App.windowMaximized) root.visibility = Window.Maximized
        if (App.benchmarkMode) App.setNav(1)
        else root.showScreen(App.navIndex)
        bootTimer.start()
    }
    // la pantalla de arranque se funde cuando la primera pantalla esta lista
    Timer {
        id: bootTimer
        interval: 700
        repeat: false
        onTriggered: {
            root.minBootPassed = true
            if (page.status === Loader.Ready) root.booted = true
        }
    }
    onClosing: (close) => {
        App.saveWindow(root.normalRect.x, root.normalRect.y, root.normalRect.width, root.normalRect.height, root.isMaximized)
        if (App.closeToTray && App.trayAvailable && !root.forceQuit) {
            // cerrar la ventana la oculta en la bandeja; se sale desde el menu de la bandeja
            close.accepted = false
            root.hide()
        } else {
            App.shutdown()
        }
    }

    Connections {
        target: App
        function onNavIndexChanged() { if (!App.miniMode) root.showScreen(App.navIndex) }
        function onToastRequested(message, kind) { toast.show(message, kind) }
        function onThemeChanged() { root.applyThemeNow() }
        function onMiniModeChanged() {
            if (App.miniMode) root.syncNormalRect()
            else root.restoreFromMini()
        }
    }

    // ---------------------------------------------------------------- fondo
    Rectangle { anchors.fill: parent; color: Theme.bg0 }
    DLBackdrop { anchors.fill: parent }

    // ---------------------------------------------------------------- shell
    DLTitleBar {
        id: titleBar
        anchors.top: parent.top
        anchors.left: parent.left
        anchors.right: parent.right
        maximized: root.isMaximized
        sidebarCollapsed: App.sidebarCollapsed
        onToggleSidebarRequested: App.toggleSidebar()
        sectionIndex: ("0" + (App.navIndex + 1)).slice(-2)
        sectionTitle: root.sectionTitles[App.navIndex] || ""
        onMinimizeRequested: root.showMinimized()
        onToggleMaximizeRequested: root.toggleMaximize()
        onCloseRequested: root.close()
    }

    DLSidebar {
        id: sidebar
        visible: !App.miniMode
        anchors.top: titleBar.bottom
        anchors.bottom: parent.bottom
        anchors.left: parent.left
        currentIndex: App.navIndex
        collapsed: App.sidebarCollapsed
        onNavRequested: (index) => App.setNav(index)
    }

    // ---------------------------------------------------------------- modo mini
    Item {
        id: miniPanel
        visible: App.miniMode
        anchors.top: titleBar.bottom
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: parent.bottom

        Column {
            anchors.fill: parent
            anchors.margins: 18
            spacing: 8
            Text {
                text: "DEADLOCK LEDGER · " + qsTr("Modo mini")
                color: Theme.accent
                font.family: Theme.fBody
                font.weight: Font.Bold
                font.pixelSize: 12
                font.letterSpacing: 2
            }
            Text {
                width: parent.width
                text: App.maskName(App.profileName) !== "" ? App.maskName(App.profileName) : qsTr("Jugador")
                color: Theme.highlight
                font.family: Theme.fDisplay
                font.pixelSize: 24
                elide: Text.ElideRight
            }
            Text {
                text: App.syncStatus
                color: App.offline ? Theme.lossLight : Theme.textDim
                font.family: Theme.fBody
                font.pixelSize: 14
            }
            Row {
                spacing: 10
                DLButton {
                    compact: true
                    icon: "refresh"
                    text: qsTr("Sincronizar")
                    enabled: !App.syncing
                    onClicked: App.syncNow()
                }
                DLButton {
                    compact: true
                    icon: "chevron-right"
                    text: qsTr("Restaurar")
                    onClicked: App.setMiniMode(false)
                }
            }
        }
    }

    Item {
        id: content
        visible: !App.miniMode
        anchors.top: titleBar.bottom
        anchors.left: sidebar.right
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        clip: true

        Loader {
            id: page
            x: 0
            y: 0
            width: content.width
            height: content.height
            asynchronous: true
            onStatusChanged: {
                if (status === Loader.Ready && root.minBootPassed) root.booted = true
            }
            onLoaded: {
                if (root.minBootPassed) root.booted = true
                if (item && Theme.motion) {
                    slideAnim.restart()
                    fadeAnim.restart()
                }
            }
        }
        // Navegacion: desplazamiento de 28 px + fundido lento (650 ms, OutQuint)
        XAnimator {
            id: slideAnim
            target: page
            from: 28
            to: 0
            duration: Theme.durScreen
            easing.type: Easing.OutQuint
            running: false
        }
        OpacityAnimator {
            id: fadeAnim
            target: page
            from: 0
            to: 1
            duration: Theme.durScreen
            easing.type: Easing.OutQuint
            running: false
        }
    }

    // ---------------------------------------------------------------- atajos
    Shortcut { sequence: "Ctrl+1"; onActivated: App.setNav(0) }
    Shortcut { sequence: "Ctrl+2"; onActivated: App.setNav(1) }
    Shortcut { sequence: "Ctrl+3"; onActivated: App.setNav(2) }
    Shortcut { sequence: "Ctrl+4"; onActivated: App.setNav(3) }
    Shortcut { sequence: "Ctrl+5"; onActivated: App.setNav(4) }
    Shortcut { sequence: "Ctrl+6"; onActivated: App.setNav(5) }
    Shortcut { sequence: "Ctrl+7"; onActivated: App.setNav(6) }
    Shortcut { sequence: "Ctrl+M"; onActivated: App.toggleMiniMode() }
    Shortcut { sequence: "F5"; onActivated: App.syncNow() }
    Shortcut { sequence: "F3"; onActivated: root.showFps = !root.showFps }
    Shortcut { sequence: "F11"; onActivated: root.toggleMaximize() }

    // ---------------------------------------------------------------- pantalla de arranque
    DLLoadScreen {
        anchors.fill: parent
        z: 200
        active: !root.booted
        opacity: root.booted ? 0 : 1
        visible: opacity > 0
        Behavior on opacity {
            enabled: Theme.motion
            NumberAnimation { duration: Theme.durSlow; easing.type: Easing.OutCubic }
        }
    }

    // ---------------------------------------------------------------- primer arranque
    DLOnboarding {
        visible: App.needsOnboarding
        anchors.top: titleBar.bottom
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        z: 140
    }

    // ---------------------------------------------------------------- overlays
    DLResizeHandles {
        anchors.fill: parent
        visible: !root.isMaximized && root.visibility !== Window.Minimized
        z: 150
        edge: root.isMaximized ? 0 : 5
    }
    DLToast {
        id: toast
        anchors.top: titleBar.bottom
        anchors.right: parent.right
        anchors.topMargin: 14
        anchors.rightMargin: 22
        z: 120
    }
    DLFpsOverlay {
        active: root.showFps
        anchors.top: titleBar.bottom
        anchors.left: sidebar.right
        anchors.topMargin: 8
        anchors.leftMargin: 10
    }
}
