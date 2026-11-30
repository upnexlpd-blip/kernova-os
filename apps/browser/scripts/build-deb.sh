#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."
version=$(node -p "require('./package.json').version")
test "$(dpkg-parsechangelog -l debian/changelog -SVersion)" = "$version"
test "$(dpkg --print-architecture)" = amd64

npm run package -- --platform=linux
app="release/$version/KERNOVA Browser-linux-x64"
output="release/$version/kernova-browser_${version}_amd64.deb"
root=$(mktemp -d)
trap 'rm -rf -- "$root"' EXIT
install -d "$root/DEBIAN" "$root/opt/kernova-browser" "$root/usr/bin"
cp -a -- "$app/." "$root/opt/kernova-browser/"
chmod 0755 "$root"
find "$root/opt/kernova-browser" -type d -exec chmod 0755 {} +
chmod 0755 "$root/opt/kernova-browser/kernova-browser"
chmod 4755 "$root/opt/kernova-browser/chrome-sandbox"

install -Dm644 debian/kernova-browser.desktop "$root/usr/share/applications/kernova-browser.desktop"
install -Dm644 debian/profile.html "$root/usr/share/kernova-browser/profile.html"
install -Dm644 ui/assets/kernova.png "$root/usr/share/icons/hicolor/256x256/apps/kernova-browser.png"
install -Dm644 LICENSE "$root/usr/share/doc/kernova-browser/copyright"
install -Dm644 ui/assets/wallpapers/CREDITS.md "$root/usr/share/doc/kernova-browser/wallpaper-credits.md"
gzip -cn debian/changelog > "$root/usr/share/doc/kernova-browser/changelog.gz"
cat > "$root/usr/bin/kernova-browser" <<'LAUNCHER'
#!/bin/sh
exec /opt/kernova-browser/kernova-browser "$@"
LAUNCHER
chmod 0755 "$root/usr/bin/kernova-browser"

cat > "$root/DEBIAN/control" <<CONTROL
Package: kernova-browser
Version: $version
Architecture: amd64
Maintainer: KERNOVA OS contributors <maintainers@kernova.invalid>
Section: web
Priority: optional
Depends: libasound2t64, libatk-bridge2.0-0t64, libc6 (>= 2.35), libcairo2, libcups2t64, libdbus-1-3, libdrm2, libexpat1, libgbm1, libglib2.0-0t64, libgtk-3-0t64, libnspr4, libnss3, libpango-1.0-0, libudev1, libx11-6, libxcb1, libxcomposite1, libxdamage1, libxext6, libxfixes3, libxkbcommon0, libxrandr2, libxshmfence1, xdg-utils
Recommends: chromium, chromium-sandbox, x-terminal-emulator
Description: KERNOVA web browser
 Chromium-backed browser with optional local Ollama chat and animated
 New Tab backgrounds.
CONTROL

dpkg-deb --root-owner-group --build "$root" "$output"
(
  cd "release/$version"
  sha256sum "$(basename "$output")" > SHA256SUMS
)
