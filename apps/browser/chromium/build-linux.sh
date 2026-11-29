#!/usr/bin/env bash
set -euo pipefail

here=$(cd "$(dirname "$0")" && pwd)
version=${KERNOVA_CHROMIUM_VERSION:-$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["version"])' "$here/upstream.json")}
revision=${KERNOVA_CHROMIUM_REVISION:-$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["revision"])' "$here/upstream.json")}
[[ "$version" =~ ^([0-9]+\.){3}[0-9]+$ && "$revision" =~ ^[0-9a-f]{40}$ ]]
[[ $(uname -sm) == "Linux x86_64" ]]
test "$(id -u)" -ne 0
root=$(realpath -m -- "${1:?Supply a dedicated Chromium build directory}")
case "$root" in *' '*) echo 'Chromium build paths cannot contain spaces.' >&2; exit 1;; esac
mkdir -p -- "$root"
if [[ ! -d "$root/depot_tools/.git" ]]; then
  git clone --depth 1 https://chromium.googlesource.com/chromium/tools/depot_tools.git "$root/depot_tools"
fi
export PATH="$root/depot_tools:$PATH"
cd "$root"
if [[ ! -e .gclient ]]; then
  gclient config --name=src https://chromium.googlesource.com/chromium/src.git
fi
if [[ ! -d src/.git ]]; then
  git init src
  git -C src remote add origin https://chromium.googlesource.com/chromium/src.git
fi
if ! git -C src cat-file -e "$revision^{commit}" 2>/dev/null; then
  git -C src -c http.version=HTTP/1.1 fetch --no-tags --depth 1 origin "refs/tags/$version"
  fetched=$(git -C src rev-parse 'FETCH_HEAD^{commit}')
  test "$fetched" = "$revision"
fi
if [[ "$(git -C src rev-parse --verify HEAD 2>/dev/null || true)" != "$revision" ]]; then
  git -C src checkout --detach "$revision"
fi
gclient sync --no-history --nohooks --revision "src@$revision"
gclient runhooks
python3 "$here/prepare.py" "$root/src" --version "$version" --revision "$revision"
restore_overlay() {
  python3 "$here/prepare.py" "$root/src" --version "$version" --revision "$revision" --restore
}
trap restore_overlay EXIT

cd "$root/src"
out="out/kernova-release"
gn gen "$out" --args='is_debug=false is_component_build=false symbol_level=0 blink_symbol_level=0 v8_symbol_level=0 chrome_pgo_phase=0 is_chrome_branded=false use_remoteexec=false'
gn check "$out" '//chrome/browser/ui/webui/kernova:*'
autoninja -C "$out" -j "${KERNOVA_BUILD_JOBS:-6}" chrome chrome_sandbox
bash "$here/package-linux.sh" "$root/src" "$root/src/$out" "$version" "$revision"
