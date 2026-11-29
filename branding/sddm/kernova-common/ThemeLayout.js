.pragma library

const themes = {
    "aurora-glass": {
        ink: "#f7fbff", accent: "#83f8ca", paper: "#0c2530", placeholder: "#aebec6",
        fieldFill: "#d9061b24", fieldStroke: "transparent", fieldRadius: 29, fieldInset: 22,
        arrowFill: "#83f8ca", arrowInk: "#082025", arrowRadius: 24,
        avatarFill: "#15394b", avatarInk: "#83f8ca", avatarStroke: "#8cebd3",
        panelFill: "#941a4450", panelBottom: "#b00c293a", panelStroke: "#826db8c4", panelRadius: 32,
        brandSize: 33, clockSize: 110, clockWeight: 400, dateSize: 37, nameSize: 40, inputSize: 23, actionSize: 23
    },
    "ohrid-dawn": {
        ink: "#381e15", accent: "#a43e1d", paper: "#f8eddf", placeholder: "#765b4d",
        fieldFill: "transparent", fieldStroke: "transparent", fieldRadius: 0, fieldInset: 6,
        avatarFill: "#e9cea9", avatarInk: "#68351f", avatarStroke: "#fff5e8",
        brandSize: 36, clockSize: 121, clockWeight: 400, dateSize: 36, nameSize: 45, inputSize: 27, actionSize: 26
    },
    "carbon": {
        ink: "#fafafa", accent: "#ff9b45", paper: "#151515", placeholder: "#f3f3f3",
        fieldFill: "#40000000", fieldStroke: "#d7d7d7", fieldRadius: 0, fieldInset: 29,
        arrowFill: "#cf5500", arrowInk: "#fffaf4", arrowRadius: 0,
        avatarFill: "#cf5500", avatarInk: "#fffaf4", avatarStroke: "transparent",
        brandSize: 45, clockSize: 200, clockWeight: 400, dateSize: 39, nameSize: 62, inputSize: 32, actionSize: 28
    },
    "porcelain": {
        ink: "#191b2a", accent: "#7042c5", paper: "#faf2ef", placeholder: "#202133",
        fieldFill: "#38ffffff", fieldStroke: "#a778fb", fieldRadius: 43, fieldInset: 38,
        arrowFill: "#362086", arrowInk: "#fffbff", arrowRadius: 34,
        avatarFill: "#d8c4f1", avatarInk: "#342080", avatarStroke: "transparent",
        brandSize: 45, clockSize: 129, clockWeight: 300, dateSize: 45, nameSize: 59, inputSize: 30, actionSize: 31
    },
    "orbit": {
        ink: "#f8faff", accent: "#81b8ff", paper: "#09162d", placeholder: "#abb5c9",
        fieldFill: "#50192b44", fieldStroke: "#7c8ba7", fieldRadius: 16, fieldInset: 24,
        arrowFill: "#0562ff", arrowInk: "#ffffff", arrowRadius: 15,
        avatarFill: "#09224c", avatarInk: "#e5f4ff", avatarStroke: "#2978bf",
        panelFill: "#ee0a1b36", panelBottom: "#f2051027", panelStroke: "#728198ae", panelRadius: 53,
        brandSize: 41, clockSize: 191, clockWeight: 400, dateSize: 39, nameSize: 49, inputSize: 29, actionSize: 28
    }
}

function positions(theme, width, height) {
    const dx = width - 1672
    const dy = height - 941
    const cx = dx / 2
    const cy = dy / 2
    switch (theme) {
    case "aurora-glass":
        return {
            mark: [45, 34, 48, 40], brand: [109, 28, 490, 52],
            clock: [536 + cx, 76 + cy, 600, 130], date: [436 + cx, 194 + cy, 800, 55],
            panel: [609 + cx, 282 + cy, 454, 470], avatar: [737 + cx, 312 + cy, 198, 198],
            name: [629 + cx, 508 + cy, 414, 57], field: [648 + cx, 583 + cy, 376, 57],
            arrow: [970 + cx, 588 + cy, 48, 48], signIn: [747 + cx, 665 + cy, 178, 56],
            sleep: [665 + cx, 779 + cy, 134, 85], switchUser: [851 + cx, 779 + cy, 169, 85],
            dividers: [[828 + cx, 795 + cy, 1, 60]], statusY: 23
        }
    case "ohrid-dawn":
        return {
            brand: [62, 29, 420, 62],
            clock: [58, 133 + cy, 415, 132], date: [67, 264 + cy, 417, 54],
            avatar: [159, 372 + cy, 183, 183], name: [53, 566 + cy, 395, 57],
            field: [57, 652 + cy, 386, 50], signIn: [54, 743 + cy, 393, 68],
            sleep: [53, 850 + dy, 146, 64], switchUser: [258, 850 + dy, 209, 64], statusY: 25
        }
    case "carbon":
        return {
            brand: [1221 + dx, 24, 292, 64],
            clock: [53, 43, 625, 210], date: [55, 242, 735, 64],
            avatar: [1065 + dx, 349 + cy, 104, 106], name: [1198 + dx, 350 + cy, 420, 105],
            field: [1065 + dx, 485 + cy, 455, 77], arrow: [1538 + dx, 485 + cy, 82, 77],
            sleep: [1145 + dx, 817 + dy, 194, 67], switchUser: [1361 + dx, 817 + dy, 280, 67], statusY: 36
        }
    case "porcelain":
        return {
            brand: [49, 28, 565, 61],
            clock: [1115 + dx, 105, 465, 143], date: [962 + dx, 233, 645, 65],
            avatar: [83, 356 + cy, 168, 168], name: [81, 527 + cy, 471, 73],
            field: [69, 629 + cy, 484, 86], arrow: [471, 638 + cy, 68, 68],
            sleep: [75, 744 + cy, 260, 64], switchUser: [75, 810 + cy, 287, 61], statusY: 23
        }
    case "orbit":
        return {
            brand: [37, 22, 565, 59],
            clock: [421 + cx, 106 + cy, 830, 205], date: [436 + cx, 290 + cy, 800, 60],
            panel: [67 + cx, 740 + dy, 1539, 159], avatar: [115 + cx, 767 + dy, 112, 112],
            name: [254 + cx, 774 + dy, 197, 89], field: [506 + cx, 786 + dy, 508, 68],
            arrow: [928 + cx, 787 + dy, 87, 67], sleep: [1132 + cx, 784 + dy, 176, 70],
            switchUser: [1346 + cx, 784 + dy, 218, 70],
            dividers: [[465 + cx, 786 + dy, 1, 68], [1068 + cx, 786 + dy, 1, 68]], statusY: 25
        }
    }
    return {}
}
