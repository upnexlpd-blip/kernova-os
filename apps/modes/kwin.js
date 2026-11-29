// One transaction per invocation. The caller owns the private session bus endpoint.
const endpoint = "/Modes";
const api = "org.kernova.Modes.Windows";
function geometry(w) {
    const box = w.frameGeometry;
    const area = workspace.clientArea(KWin.MaximizeArea, w.output, workspace.currentDesktop);
    return {
        monitor: w.output.name, workspace: w.desktops.length ? w.desktops[0].id : "*",
        x: box.x - area.x, y: box.y - area.y, width: box.width, height: box.height
    };
}
function arrange(w, p) {
    const desk = workspace.desktops.find(d => d.id === p.workspace) || workspace.currentDesktop;
    const output = workspace.screens.find(o => o.name === p.monitor) || workspace.activeScreen;
    const area = workspace.clientArea(KWin.MaximizeArea, output, desk);
    if (p.workspace) w.desktops = p.workspace === "*" ? [] : [desk];
    if (!w.moveable || !w.resizeable || w.fullScreen) return;
    w.setMaximize(false, false);
    const half = Math.round(area.width / 2);
    const width = p.side ? (p.side === "left" ? half : area.width - half) : Math.min(p.width, area.width);
    const height = p.side ? area.height : Math.min(p.height, area.height);
    const x = p.side ? (p.side === "left" ? 0 : half) : Math.max(0, Math.min(p.x, area.width - width));
    const y = p.side ? 0 : Math.max(0, Math.min(p.y, area.height - height));
    w.frameGeometry = {x: area.x + x, y: area.y + y, width, height};
}
callDBus(destination, endpoint, api, "Request", raw => {
    try {
        const request = JSON.parse(raw);
        const result = [];
        for (const w of workspace.windowList()) {
            if (!w.normalWindow || w.specialWindow || w.transient || !w.output) continue;
            const id = String(w.internalId);
            if (request[id]) {
                const p = request[id];
                if (p.place) arrange(w, p.place);
                w.minimized = false;
                if (p.focus) workspace.activeWindow = w;
            }
            result.push({id, app: String(w.desktopFileName || w.resourceClass), pid: w.pid,
                title: w.caption, place: geometry(w)});
        }
        callDBus(destination, endpoint, api, "Result", JSON.stringify(result));
    } catch (e) {
        callDBus(destination, endpoint, api, "Result", JSON.stringify({error: String(e)}));
    }
});
