#!/usr/bin/env bash
set -euo pipefail

here=$(cd "$(dirname "$0")" && pwd)
src=$(realpath -- "${1:?Chromium source directory required}")
build=$(realpath -- "${2:?Chromium build output required}")
version="${3:?Chromium version required}"
revision="${4:?Chromium revision required}"
package_revision=${KERNOVA_PACKAGE_REVISION:-1}
[[ "$version" =~ ^([0-9]+\.){3}[0-9]+$ && "$revision" =~ ^[0-9a-f]{40}$ ]]
[[ "$package_revision" =~ ^[1-9][0-9]*$ ]]
test "$(dpkg --print-architecture)" = amd64
test "$(git -C "$src" rev-parse HEAD)" = "$revision"
test -x "$build/chrome"
test -x "$build/chrome_sandbox"

output="$here/../release/chromium/$version"
mkdir -p -- "$output"
stage=$(mktemp -d)
trap 'rm -rf -- "$stage"' EXIT
chmod 0755 "$stage"
app="$stage/opt/kernova-chromium"
install -d "$stage/DEBIAN" "$app" "$stage/usr/bin"
install -m755 "$build/chrome" "$app/chrome"
install -m4755 "$build/chrome_sandbox" "$app/chrome-sandbox"
install -m755 "$build/chrome_crashpad_handler" "$app/chrome_crashpad_handler"
snapshot=v8_context_snapshot.bin
[[ -f "$build/$snapshot" ]] || snapshot=snapshot_blob.bin
cp -- "$build"/*.pak "$build/icudtl.dat" "$build/$snapshot" "$app/"
cp -a -- "$build/locales" "$app/"
for file in "$build"/*.so "$build"/*.so.* "$build/vk_swiftshader_icd.json"; do
  [[ -f "$file" ]] || continue
  cp -- "$file" "$app/"
done
install -Dm644 "$src/LICENSE" "$stage/usr/share/doc/kernova-chromium/copyright"
gzip -n -9 -c "$here/debian/changelog" > "$stage/usr/share/doc/kernova-chromium/changelog.Debian.gz"
install -Dm644 "$here/../ui/assets/wallpapers/CREDITS.md" \
  "$stage/usr/share/doc/kernova-chromium/wallpaper-credits.md"
install -Dm644 "$here/ui/assets/weather/CREDITS.md" \
  "$stage/usr/share/doc/kernova-chromium/weather-photo-credits.md"
install -Dm644 "$here/../ui/assets/kernova.png" \
  "$stage/usr/share/icons/hicolor/512x512/apps/kernova-chromium.png"
install -Dm644 "$here/kernova-chromium.desktop" \
  "$stage/usr/share/applications/kernova-chromium.desktop"
install -Dm644 "$here/com.kernova_os.KernovaChromium.metainfo.xml" \
  "$stage/usr/share/metainfo/com.kernova_os.KernovaChromium.metainfo.xml"
install -Dm755 "$here/kernova-chromium" "$stage/usr/bin/kernova-chromium"
install -Dm644 "$here/permissions.json" \
  "$stage/etc/kernova-chromium/policies/managed/permissions.json"

cat > "$stage/DEBIAN/control" <<CONTROL
Package: kernova-chromium
Version: $version-$package_revision
Architecture: amd64
Maintainer: KERNOVA OS contributors <maintainers@kernova.invalid>
Section: web
Priority: optional
Depends: libasound2t64, libatk-bridge2.0-0t64, libc6, libcairo2, libcups2t64, libdbus-1-3, libdrm2, libexpat1, libgbm1, libglib2.0-0t64, libgtk-3-0t64, libnspr4, libnss3, libpango-1.0-0, libudev1, libx11-6, libxcb1, libxcomposite1, libxdamage1, libxext6, libxfixes3, libxkbcommon0, libxrandr2, libxshmfence1, xdg-utils
Breaks: kernova-chromium-common (<< $version-$package_revision), kernova-chromium-binary (<< $version-$package_revision)
Replaces: kernova-chromium-common (<< $version-$package_revision), kernova-chromium-binary (<< $version-$package_revision)
Description: KERNOVA Browser built directly from Chromium
 Chromium desktop browser with KERNOVA backgrounds and a local Ollama sidebar.
CONTROL

deb="kernova-chromium_${version}-${package_revision}_amd64.deb"
dpkg-deb --root-owner-group --build "$stage" "$output/$deb"
printf 'Chromium version: %s\nChromium revision: %s\n' "$version" "$revision" \
  > "$output/CHROMIUM_SOURCE.txt"
(cd "$output" && sha256sum "$deb" CHROMIUM_SOURCE.txt > SHA256SUMS)
