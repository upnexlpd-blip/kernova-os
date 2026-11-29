"""Build Plasma look-and-feel packages from KERNOVA Appearance's theme manifest."""
import configparser
import json
from pathlib import Path
import sys


def build(root, target):
    manifest = json.loads((root / "branding/cinnamon/themes.json").read_text())
    for name in ("Carbon", "Ember", "Aurora"):
        palette = manifest[name]
        scheme = "Kernova" + name
        def rgb(key):
            h = palette[key].lstrip("#")
            return ",".join(str(int(h[i:i + 2], 16)) for i in (0, 2, 4))

        colors = configparser.ConfigParser(interpolation=None)
        colors.optionxform = str
        colors.read(root / "branding/KernovaNight.colors")
        colors["General"].update(Name="KERNOVA " + name, ColorScheme=scheme)
        for group, background in {"Window": "bg", "View": "base", "Button": "side", "Header": "panel",
                                  "Tooltip": "side", "Complementary": "panel", "Selection": "accent"}.items():
            values = colors["Colors:" + group]
            selected = group == "Selection"
            values.update(BackgroundNormal=rgb(background), BackgroundAlternate=rgb(background if selected else "side"),
                          ForegroundNormal=rgb("ink" if selected else "fg"), DecorationFocus=rgb("accent"),
                          DecorationHover=rgb("accent"), ForegroundLink=rgb("ink" if selected else "accent"))
        colors["WM"].update(activeBackground=rgb("panel"), activeForeground=rgb("panel_text"),
                            inactiveBackground=rgb("side"), inactiveForeground=rgb("fg"))
        out = target / "color-schemes"
        out.mkdir(parents=True, exist_ok=True)
        with (out / (scheme + ".colors")).open("w") as f:
            colors.write(f, space_around_delimiters=False)
        ident = "org.kernova." + name.lower()
        package = target / "plasma/look-and-feel" / ident
        (package / "contents").mkdir(parents=True, exist_ok=True)
        metadata = {"KPackageStructure": "Plasma/LookAndFeel", "KPlugin": {
            "Id": ident, "Name": "KERNOVA " + name, "Description": palette["tag"], "License": "MIT"}}
        (package / "metadata.json").write_text(json.dumps(metadata, indent=2) + "\n")
        defaults = (root / "branding/org.kernova.night/contents/defaults").read_text()
        (package / "contents/defaults").write_text(defaults.replace("KernovaNight", scheme).replace("Parallax", scheme))
        wallpaper = target / "wallpapers" / scheme
        images = wallpaper / "contents/images"
        images.mkdir(parents=True, exist_ok=True)
        (wallpaper / "metadata.json").write_text(json.dumps({"KPlugin": {"Id": scheme, "Name": "KERNOVA " + name}}))
        (images / "1920x1080.jpg").symlink_to(f"../../../../themes/KERNOVA-{name}/backgrounds/wallpaper.jpg")


if __name__ == "__main__":
    build(Path("."), Path(sys.argv[1]))
