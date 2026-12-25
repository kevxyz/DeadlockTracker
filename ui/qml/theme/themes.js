.pragma library

// Catalogo de temas de la app. Cada tema representa a un heroe de Deadlock:
// paleta completa, retrato, emblema y efecto animado propio del fondo.
var list = [
    {
        id: "grey-talon", name: "Grey Talon", hero: "grey-talon", emblem: "arrow", effect: "feathers",
        bg0: "#060909", bg1: "#0A1011", bg2: "#0F1819", bg3: "#162426", bgHover: "#1D3032",
        panel: "#0C1415", panelDeep: "#070C0D",
        accent: "#6FBFA0", accentDeep: "#1E5C52", accentSoft: "#A9DCC4",
        gold: "#D2A75C", highlight: "#F2E8CF", brass: "#8E7C55", brassDim: "#4C4636",
        text: "#ECE5D4", textDim: "#A5A99C", textMute: "#6C7972"
    },
    {
        id: "rem", name: "Rem", hero: "rem", emblem: "helper", effect: "dream",
        bg0: "#070818", bg1: "#0B0D24", bg2: "#111533", bg3: "#191F47", bgHover: "#232B5C",
        panel: "#0D102B", panelDeep: "#080A1D",
        accent: "#93A2FF", accentDeep: "#3B4199", accentSoft: "#C7CEFF",
        gold: "#F3BE78", highlight: "#FFF6E0", brass: "#8C86C4", brassDim: "#474576",
        text: "#F1EEFF", textDim: "#B4B0DA", textMute: "#7B78A8",
        icons: {
            dashboard: "moon", history: "pillow", heroes: "helper", trends: "stars",
            settings: "candle", detail: "zzz", soul: "stars", spark: "stars"
        }
    },
    {
        id: "infernus", name: "Infernus", hero: "infernus", emblem: "flame", effect: "fire",
        bg0: "#0B0605", bg1: "#140A08", bg2: "#1E0F0B", bg3: "#2B1610", bgHover: "#3A1E15",
        panel: "#120908", panelDeep: "#0A0504",
        accent: "#FF7A3D", accentDeep: "#7A2A12", accentSoft: "#FFB48A",
        gold: "#FFC65C", highlight: "#FFE9CC", brass: "#A0704C", brassDim: "#553829",
        text: "#F5E7DA", textDim: "#C0A99A", textMute: "#8A7265"
    },
    {
        id: "haze", name: "Haze", hero: "haze", emblem: "eye", effect: "smoke",
        bg0: "#090611", bg1: "#100B1B", bg2: "#181026", bg3: "#221835", bgHover: "#2E2146",
        panel: "#0E0A18", panelDeep: "#080510",
        accent: "#C77DFF", accentDeep: "#5B2A8A", accentSoft: "#E3BBFF",
        gold: "#F2B25C", highlight: "#FBF0FF", brass: "#9578A8", brassDim: "#4B3A58",
        text: "#F2E9F8", textDim: "#BCAACB", textMute: "#857293"
    },
    {
        id: "wraith", name: "Wraith", hero: "wraith", emblem: "soul", effect: "cards",
        bg0: "#08070C", bg1: "#100D18", bg2: "#181325", bg3: "#221B34", bgHover: "#2E2546",
        panel: "#0D0B14", panelDeep: "#07060B",
        accent: "#9B7BFF", accentDeep: "#3E2C87", accentSoft: "#CBB8FF",
        gold: "#D7B26A", highlight: "#F5EBD5", brass: "#8F7C5A", brassDim: "#484030",
        text: "#EDE7F5", textDim: "#B0A7C2", textMute: "#7A7290"
    },
    {
        id: "seven", name: "Seven", hero: "seven", emblem: "bolt", effect: "storm",
        bg0: "#05090C", bg1: "#0A1116", bg2: "#101B23", bg3: "#172833", bgHover: "#213744",
        panel: "#090F14", panelDeep: "#05080B",
        accent: "#4FD8E8", accentDeep: "#175A66", accentSoft: "#A6EEF5",
        gold: "#E8C25C", highlight: "#EAFBFF", brass: "#6B8B90", brassDim: "#33474A",
        text: "#E4F1F5", textDim: "#9FB4BD", textMute: "#6A808A"
    },
    {
        id: "yamato", name: "Yamato", hero: "yamato", emblem: "swords", effect: "petals",
        bg0: "#0C0607", bg1: "#150A0B", bg2: "#1E0E10", bg3: "#2B1517", bgHover: "#3A1D20",
        panel: "#120809", panelDeep: "#090405",
        accent: "#E85A5A", accentDeep: "#7A1F24", accentSoft: "#FFA6A1",
        gold: "#D7B26A", highlight: "#F7E9DC", brass: "#94765A", brassDim: "#4C3C30",
        text: "#F2E4E1", textDim: "#BFA5A3", textMute: "#8A7271"
    },
    {
        id: "kelvin", name: "Kelvin", hero: "kelvin", emblem: "snow", effect: "ice",
        bg0: "#050B12", bg1: "#08121C", bg2: "#0D1C2B", bg3: "#13283C", bgHover: "#1B3852",
        panel: "#07101A", panelDeep: "#04090F",
        accent: "#6FC8FF", accentDeep: "#1F5F8A", accentSoft: "#BDE6FF",
        gold: "#E8D9A0", highlight: "#F2FAFF", brass: "#7E97A8", brassDim: "#3C4E5C",
        text: "#E4F2FB", textDim: "#9FB7C7", textMute: "#6A8394"
    },
    {
        id: "dynamo", name: "Dynamo", hero: "dynamo", emblem: "spark", effect: "cosmos",
        bg0: "#070914", bg1: "#0B1022", bg2: "#121A33", bg3: "#1B2647", bgHover: "#25335C",
        panel: "#0A0E1E", panelDeep: "#060810",
        accent: "#8CA4FF", accentDeep: "#34468F", accentSoft: "#C6D2FF",
        gold: "#F5B85C", highlight: "#FFF3DB", brass: "#9A8E78", brassDim: "#4A4438",
        text: "#ECEEFB", textDim: "#AEB4CE", textMute: "#7C83A1"
    },
    {
        id: "ivy", name: "Ivy", hero: "ivy", emblem: "leaf", effect: "leaves",
        bg0: "#050A08", bg1: "#0A1310", bg2: "#101D18", bg3: "#182B23", bgHover: "#213A2F",
        panel: "#08100D", panelDeep: "#050907",
        accent: "#7BD88F", accentDeep: "#245E3A", accentSoft: "#B6F0C2",
        gold: "#C9B06A", highlight: "#F0F7E8", brass: "#7E8C68", brassDim: "#3C4634",
        text: "#E8F2E6", textDim: "#A8BCA9", textMute: "#748A78"
    },
    {
        id: "lady-geist", name: "Lady Geist", hero: "lady-geist", emblem: "heart", effect: "wisps",
        bg0: "#0B0608", bg1: "#150A0E", bg2: "#1F0E14", bg3: "#2C141C", bgHover: "#3A1C26",
        panel: "#12080C", panelDeep: "#090406",
        accent: "#62D8E2", accentDeep: "#1E5C66", accentSoft: "#B2EEF4",
        gold: "#E37C86", highlight: "#FBEFF0", brass: "#9C7B84", brassDim: "#523D44",
        text: "#F6E9EC", textDim: "#C5A9B0", textMute: "#8F757D"
    },
    {
        id: "holliday", name: "Holliday", hero: "holliday", emblem: "target", effect: "dust",
        bg0: "#0B0806", bg1: "#14100A", bg2: "#1E170E", bg3: "#2A2014", bgHover: "#3A2C1B",
        panel: "#120E09", panelDeep: "#090705",
        accent: "#F0A64F", accentDeep: "#7A4A16", accentSoft: "#FFD39C",
        gold: "#58C9B4", highlight: "#FFF0D7", brass: "#9A8868", brassDim: "#4E4434",
        text: "#F5EADA", textDim: "#C2B09A", textMute: "#8C7A66"
    }
,
    {
        id: "abrams", name: "Abrams", hero: "abrams", emblem: "shield", effect: "smoke",
        bg0: "#0A0907", bg1: "#12100D", bg2: "#1B1712", bg3: "#27211A", bgHover: "#342C22",
        panel: "#14110E", panelDeep: "#0B0907",
        accent: "#C9A26B", accentDeep: "#5C4325", accentSoft: "#E6CFA8",
        gold: "#E8D08A", highlight: "#F5EFE2", brass: "#8C7A5A", brassDim: "#4A4030",
        text: "#F0EAE0", textDim: "#B8AFA0", textMute: "#847B6E"
    },
    {
        id: "bebop", name: "Bebop", hero: "bebop", emblem: "bolt", effect: "spark",
        bg0: "#060A0D", bg1: "#0A1116", bg2: "#0F1A22", bg3: "#162633", bgHover: "#1E3344",
        panel: "#091016", panelDeep: "#05090C",
        accent: "#5BB8E8", accentDeep: "#1F567A", accentSoft: "#A8DDF5",
        gold: "#E8C25C", highlight: "#EAF6FB", brass: "#6B8B90", brassDim: "#33474A",
        text: "#E4F1F5", textDim: "#9FB4BD", textMute: "#6A808A"
    },
    {
        id: "calico", name: "Calico", hero: "calico", emblem: "heart", effect: "stars",
        bg0: "#0C0810", bg1: "#140E1A", bg2: "#1E1526", bg3: "#2A1E36", bgHover: "#382848",
        panel: "#120C18", panelDeep: "#09060E",
        accent: "#D88CFF", accentDeep: "#6A3A8A", accentSoft: "#F0C8FF",
        gold: "#FFC65C", highlight: "#FDF0FF", brass: "#9A78A8", brassDim: "#4E3D58",
        text: "#F2E9F8", textDim: "#BCAACB", textMute: "#857293"
    },
    {
        id: "hidden-king", name: "Hidden King", hero: "hidden-king", emblem: "diamond", effect: "gold",
        logo: "api/patrons/hidden_king_name.png",
        bg0: "#0A0703", bg1: "#120D06", bg2: "#1C140A", bg3: "#2A1E0F", bgHover: "#3A2A15",
        panel: "#140F08", panelDeep: "#0A0704",
        accent: "#F2B14A", accentDeep: "#8A5514", accentSoft: "#FFD58A",
        gold: "#FFC65C", highlight: "#FFF0D0", brass: "#B08A4E", brassDim: "#57452A",
        text: "#F6EBD6", textDim: "#C9B793", textMute: "#93805F"
    },
    {
        id: "archmother", name: "Archmother", hero: "archmother", emblem: "eye", effect: "sapphire",
        logo: "api/patrons/archmother_name.png",
        bg0: "#03070F", bg1: "#07101F", bg2: "#0C1A33", bg3: "#12264A", bgHover: "#1B3566",
        panel: "#081326", panelDeep: "#040A15",
        accent: "#5AA7FF", accentDeep: "#1E4E9E", accentSoft: "#A9D4FF",
        gold: "#E7C873", highlight: "#EFF7FF", brass: "#7089B0", brassDim: "#36435C",
        text: "#E6F0FC", textDim: "#A9BCD8", textMute: "#7188A8"
    }]

// Alias antiguo del tema base (antes "verdigris")
var aliases = { "verdigris": "grey-talon" }

function normalize(id) {
    return aliases[id] || id
}

function byId(id) {
    var key = normalize(id)
    for (var i = 0; i < list.length; i++) {
        if (list[i].id === key) return list[i]
    }
    return list[0]
}

function has(id) {
    var key = normalize(id)
    for (var i = 0; i < list.length; i++) {
        if (list[i].id === key) return true
    }
    return false
}
