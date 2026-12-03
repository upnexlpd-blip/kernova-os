#!/usr/bin/env python3
"""Apply the KERNOVA UI overlay to a pinned, detached Chromium checkout."""

import argparse
import base64
import json
from pathlib import Path
import re
import subprocess

HERE = Path(__file__).resolve().parent
BROWSER = HERE.parent
CHROME = "chrome/browser"
WEBUI = f"{CHROME}/ui/webui"
TOOLBAR = f"{CHROME}/ui/views/toolbar"
DEST = f"{WEBUI}/kernova"


def replace_once(text, before, after):
    if text.count(before) != 1:
        raise ValueError(f"expected a single upstream anchor: {before[:180]}")
    return text.replace(before, after, 1)


def linux_dep(text, target, label):
    start = text.index(f'source_set("{target}") {{')
    end = text.index("\n}\n", start)
    return text[:end] + f'\n  if (is_linux) {{\n    deps += [ "{label}" ]\n  }}' + text[end:]


def add_web_ui(text):
    anchor = '#include "chrome/browser/ui/webui/new_tab_page/new_tab_page_ui.h"'
    text = replace_once(text, anchor, '#if BUILDFLAG(IS_LINUX)\n' +
                        '#include "chrome/browser/ui/webui/kernova/kernova_ui.h"\n' +
                        '#endif\n' + anchor)
    anchor = "  map.AddWebUIConfig(std::make_unique<AccessibilityUIConfig>());"
    return replace_once(text, anchor, """#if BUILDFLAG(IS_LINUX)
  map.AddWebUIConfig(std::make_unique<kernova::NewTabUIConfig>());
  map.AddWebUIConfig(std::make_unique<kernova::PanelUIConfig>());
  map.AddWebUIConfig(std::make_unique<kernova::WidgetsUIConfig>());
#endif
""" + anchor)


def rewrite_new_tab(text):
    anchor = "// Handles the rewriting of the new tab page URL based on group policy."
    text = replace_once(text, anchor, """#if BUILDFLAG(IS_LINUX)
bool HandleKernovaNewTab(GURL* url, content::BrowserContext* browser_context) {
  if (!url->SchemeIs(content::kChromeUIScheme) ||
      url->host() != chrome::kChromeUINewTabHost ||
      !Profile::FromBrowserContext(browser_context)->IsRegularProfile()) {
    return false;
  }
  *url = GURL("chrome://kernova-new-tab/");
  return true;
}

bool ReverseKernovaNewTab(GURL* url, content::BrowserContext* browser_context) {
  if (!url->SchemeIs(content::kChromeUIScheme) ||
      url->host() != "kernova-new-tab") {
    return false;
  }
  *url = GURL(chrome::kChromeUINewTabURL);
  return true;
}
#endif

""" + anchor)
    anchor = "  // Handler to rewrite chrome://newtab for InstantExtended."
    return replace_once(text, anchor, """#if BUILDFLAG(IS_LINUX)
  handler->AddHandlerPair(&HandleKernovaNewTab, &ReverseKernovaNewTab);
#endif
""" + anchor)


def add_toolbar_button(text):
    anchor = '#include "chrome/browser/profiles/profile.h"'
    text = replace_once(text, anchor, anchor + """
#if BUILDFLAG(IS_LINUX)
#include "chrome/browser/ui/webui/kernova/kernova_toolbar.h"
#include "chrome/browser/ui/webui/kernova/kernova_widgets_dock.h"
#endif
""")
    anchor = ("    location_bar_ = toolbar_webview_->GetLocationBar();\n  }\n\n"
              "  bool is_glic_left_of_profile =")
    return replace_once(text, anchor, """    location_bar_ = toolbar_webview_->GetLocationBar();
  }

#if BUILDFLAG(IS_LINUX)
  if (browser_->GetType() == BrowserWindowInterface::TYPE_NORMAL &&
      browser_->GetProfile()->IsRegularProfile()) {
    AddChildView(kernova::CreateAskButton(*browser_));
    AddChildView(kernova::CreateWidgetsButton(browser_->GetProfile(), *browser_view_));
  }
#endif

  bool is_glic_left_of_profile =""")


def add_widgets_layout(text):
    includes = '#include "chrome/browser/ui/views/frame/multi_contents_view.h"'
    text = replace_once(text, includes, includes + """
#if BUILDFLAG(IS_LINUX)
#include "chrome/browser/ui/webui/kernova/kernova_widgets_dock.h"
#endif
""")
    anchor = "  int content_left = params.visual_client_area.x();"
    return replace_once(text, anchor, """#if BUILDFLAG(IS_LINUX)
  if (auto* widgets = kernova::WidgetsDock::Find(*views().browser_view)) {
    gfx::Rect bounds;
    const auto position = widgets->dock_position();
    const gfx::Rect area = params.visual_client_area;
    if (position != kernova::DockPosition::kHidden &&
        delegate().IsToolbarVisible() && area.height() >= 225) {
      const bool compact = position == kernova::DockPosition::kTop ||
                           area.width() < 490;
      if (compact) {
        bounds = gfx::Rect(area.x(), area.y(), area.width(), 126);
        params.SetTop(bounds.bottom());
        unclipped_contents_region.set_y(bounds.bottom());
        unclipped_contents_region.set_height(params.visual_client_area.height());
      } else {
        const int width = std::min(260, area.width() / 3);
        const bool left = position == kernova::DockPosition::kLeft;
        bounds = gfx::Rect(left ? area.x() : area.right() - width, area.y(),
                           width, area.height());
        params.InsetHorizontal(width, left);
        InsetHorizontal(unclipped_contents_region, width, left);
      }
    }
    layout.AddChild(widgets, bounds, !bounds.IsEmpty());
  }
#endif

""" + anchor)


def linux_world(text):
    anchor = "  // Numbers for isolated worlds for extensions are set in"
    return replace_once(text, anchor, """#if BUILDFLAG(IS_LINUX)
  ISOLATED_WORLD_ID_KERNOVA,
#endif
""" + anchor)


def side_panel_entry(text):
    anchor = next(line for line in text.splitlines(keepends=True)
                  if "/* Contextual Entries */" in line)
    return replace_once(text, anchor,
                        '  V(kKernova, kActionSidePanelShowKernova, "Kernova")' + " " * 23 +
                        "\\\n" + anchor)


def register_panel_action(text):
    anchor = ("  root_action_item_->AddChild(\n"
              "      SidePanelAction(SidePanelEntryId::kBookmarks,")
    return replace_once(text, anchor, """#if BUILDFLAG(IS_LINUX)
  if (bwi->GetType() == BrowserWindowInterface::TYPE_NORMAL &&
      profile->IsRegularProfile()) {
    root_action_item_->AddChild(
        SidePanelAction(SidePanelEntryId::kKernova, IDS_KERNOVA_PANEL_TITLE,
                        IDS_KERNOVA_PANEL_TITLE, omnibox::kSparkIcon,
                        kActionSidePanelShowKernova, bwi, /*is_pinnable=*/false)
            .Build());
  }
#endif

""" + anchor)


def branding(text):
    for old, new in {
        "PRODUCT_FULLNAME=Chromium\n": "PRODUCT_FULLNAME=KERNOVA Browser\n",
        "PRODUCT_SHORTNAME=Chromium\n": "PRODUCT_SHORTNAME=KERNOVA\n",
        "PRODUCT_INSTALLER_FULLNAME=Chromium Installer\n":
            "PRODUCT_INSTALLER_FULLNAME=KERNOVA Browser Installer\n",
        "PRODUCT_INSTALLER_SHORTNAME=Chromium Installer\n":
            "PRODUCT_INSTALLER_SHORTNAME=KERNOVA Installer\n",
    }.items():
        text = replace_once(text, old, new)
    return text


def panel_string(text):
    anchor = '      <message name="IDS_TASK_MANAGER_WEBUI_TOOLBAR"'
    return replace_once(text, anchor, """      <message name="IDS_KERNOVA_PANEL_TITLE" desc="Task Manager title for the KERNOVA local AI sidebar." translateable="false">
        KERNOVA
      </message>
""" + anchor)


def add_variant(text, name, value):
    anchor = f'<variants name="{name}">\n'
    return replace_once(text, anchor, anchor + f'  <variant name="{value}"/>\n')


def scope_linux_profiles(text):
    return replace_once(text, '  std::string data_dir_basename = "chromium";',
                        '  std::string data_dir_basename = "kernova-chromium";')


def scope_linux_policies(text):
    before = '#else\nconst char kPolicyPath[] = "/etc/chromium/policies";'
    return replace_once(text, before, '''#elif BUILDFLAG(IS_LINUX)
const char kPolicyPath[] = "/etc/kernova-chromium/policies";
#else
const char kPolicyPath[] = "/etc/chromium/policies";''')


def open_web_popups_in_tabs(text):
    marker = ("  WebContents* contents_to_navigate_or_insert =\n"
              "      params->contents_to_insert.get();")
    return replace_once(text, marker, """#if BUILDFLAG(IS_LINUX)
  // Retain the WebContents Chromium already created for the opener. Changing
  // its disposition keeps the navigation, referrer, opener and POST data.
  if (params->disposition == WindowOpenDisposition::kNewPopup &&
      params->browser && params->source_contents && params->contents_to_insert &&
      params->browser->GetType() == BrowserWindowInterface::TYPE_NORMAL &&
      params->source_contents->GetLastCommittedURL().SchemeIsHTTPOrHTTPS()) {
    params->disposition = WindowOpenDisposition::kNewForegroundTab;
  }
#endif

""" + marker)


def changes():
    return {
        f"{WEBUI}/BUILD.gn": lambda value: linux_dep(value, "configs", f"//{DEST}"),
        f"{WEBUI}/chrome_web_ui_configs.cc": add_web_ui,
        f"{CHROME}/chrome_content_browser_client.cc": rewrite_new_tab,
        f"{TOOLBAR}/BUILD.gn": lambda value: linux_dep(
            linux_dep(value, "impl", f"//{DEST}:toolbar"), "impl", f"//{DEST}:widgets_dock"),
        f"{TOOLBAR}/toolbar_view.cc": add_toolbar_button,
        f"{CHROME}/ui/views/frame/BUILD.gn": lambda value: linux_dep(
            value, "browser_view_tabbed_layout_impl", f"//{DEST}:widgets_dock"),
        f"{CHROME}/ui/views/frame/layout/browser_view_tabbed_layout_impl.cc":
            add_widgets_layout,
        f"{CHROME}/ui/side_panel/side_panel_entry_id.h": side_panel_entry,
        f"{CHROME}/ui/actions/chrome_action_id.h": lambda value: replace_once(
            value, "  E(kActionSidePanelShowLens) ",
            "  E(kActionSidePanelShowKernova) \\\n  E(kActionSidePanelShowLens) "),
        f"{CHROME}/ui/browser_actions.cc": register_panel_action,
        "chrome/common/chrome_isolated_world_ids.h": linux_world,
        "chrome/app/theme/chromium/BRANDING": branding,
        "chrome/common/chrome_paths_linux.cc": scope_linux_profiles,
        "components/policy/core/common/policy_paths.cc": scope_linux_policies,
        f"{CHROME}/ui/navigator/browser_navigator.cc": open_web_popups_in_tabs,
        "chrome/app/generated_resources.grd": panel_string,
        "tools/metrics/histograms/metadata/page/histograms.xml":
            lambda value: add_variant(add_variant(add_variant(add_variant(add_variant(
                value, "WebUIName", ".KernovaPanel"), "WebUIHost", "kernova-new-tab"),
                "WebUIHost", "kernova-panel.top-chrome"), "WebUIName", ".KernovaWidgets"),
                "WebUIHost", "kernova-widgets"),
        "tools/metrics/histograms/metadata/browser/histograms.xml":
            lambda value: add_variant(value, "SidePanelEntry", "Kernova"),
    }


def extract(text, start, end):
    begin = text.index(start)
    limit = text.index(end, begin)
    return text[begin:limit]


def resource_html():
    source = (BROWSER / "ui/index.html").read_text(encoding="utf-8")
    symbols = extract(source, '  <svg class="icon-definitions"', '  <div id="browser-shell">')
    home = extract(source, '<div id="home-view"', '<div id="page-error"')
    home = replace_once(home, 'class="home-view" hidden', 'class="home-view"')
    home = replace_once(home, "Search Google or enter a URL", "Search the web or enter a URL")
    side = extract(source, '<aside id="side-panel"', '    </main>')
    side = replace_once(side, 'aria-label="Browser sidebar" hidden', 'aria-label="Browser sidebar"')
    replacements = (
        ('<section id="panel-saved"', '<section id="panel-history"', "saved",
         "Saved bookmarks", "Bookmarks", "bookmarks", "Open bookmarks"),
        ('<section id="panel-history"', '<section id="panel-settings"', "history",
         "Browsing history", "History", "history", "Open browsing history"),
        ('<div class="settings-group"><h3>Browsing</h3>',
         '<span class="setting-label">Appearance</span>', None, None, None,
         "search", "Search engine settings"),
    )
    for start, end, slug, label, title, page, button in replacements:
        action = f'<button type="button" class="secondary-button" data-browser-page="{page}">{button}</button>'
        if slug:
            content = (f'<section id="panel-{slug}" class="panel-view scroll-panel" '
                       f'role="tabpanel" aria-label="{label}" hidden>'
                       f'<div class="panel-heading"><h2>{title}</h2></div>'
                       f'<div class="panel-empty">{action}</div></section>\n')
        else:
            content = f'<div class="settings-group"><h3>Browsing</h3>{action}'
        side = replace_once(side, extract(side, start, end), content)

    def page(script, body, mode, title):
        return f"""<!doctype html>
<html lang="en" data-theme="light">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<link rel="stylesheet" href="styles.css">
<link rel="stylesheet" href="adapter.css">
<script src="{script}" defer></script>
</head>
<body class="kernova-{mode}">
{symbols}{body}</body>
</html>
"""

    return (page("new-tab.js", home, "home", "New Tab"),
            page("sidebar.js", side, "panel", "KERNOVA"))


def resource_header():
    home, side = resource_html()
    resources = {
        "WidgetsHtml": (HERE / "ui/widgets.html").read_text(encoding="utf-8"),
        "WidgetsCss": (HERE / "ui/widgets.css").read_text(encoding="utf-8"),
        "WidgetsJs": (HERE / "ui/widgets.js").read_text(encoding="utf-8"),
        "NewTabHtml": home,
        "PanelHtml": side,
        "Styles": (BROWSER / "ui/styles.css").read_text(encoding="utf-8"),
        "Adapter": (HERE / "ui/adapter.css").read_text(encoding="utf-8"),
        "NewTab": (HERE / "ui/new-tab.js").read_text(encoding="utf-8"),
        "Sidebar": (HERE / "ui/sidebar.js").read_text(encoding="utf-8"),
    }
    data = ["// Generated by KERNOVA prepare.py.\n#pragma once\n#include <string_view>\n",
            "\nnamespace kernova::resources {\n"]
    for key, value in resources.items():
        if ')kvn"' in value:
            raise ValueError(f"unexpected C++ raw string terminator in {key}")
        data.append(f'inline constexpr char k{key}Bytes[] = R"kvn({value})kvn";\n')
        data.append(f'inline constexpr std::string_view k{key}{{k{key}Bytes, sizeof(k{key}Bytes) - 1}};\n')
    wallpapers = BROWSER / "ui/assets/wallpapers"
    weather = HERE / "ui/assets/weather"
    photographs = {
        "Space": wallpapers / "space.jpg",
        "Nature": wallpapers / "nature.jpg",
        "City": wallpapers / "city.jpg",
        "WeatherClearDay": weather / "clear-day.jpg",
        "WeatherClearNight": weather / "clear-night.jpg",
        "WeatherCloudy": weather / "cloudy.jpg",
        "WeatherRain": weather / "rain.jpg",
        "WeatherSnow": weather / "snow.jpg",
        "WeatherStorm": weather / "storm.jpg",
        "WeatherFog": weather / "fog.jpg",
    }
    for scene, path in photographs.items():
        encoded = base64.b64encode(path.read_bytes()).decode("ascii")
        data.append(f"inline constexpr char k{scene}Bytes[] =\n")
        data.extend(f'    "{encoded[pos:pos + 4096]}"\n' for pos in range(0, len(encoded), 4096))
        data.append(f';\ninline constexpr std::string_view k{scene}{{k{scene}Bytes, sizeof(k{scene}Bytes) - 1}};\n')
    data.append("}  // namespace kernova::resources\n")
    return "".join(data)


def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args]).decode("utf-8")


def prepare(root, revision, version, check_layout, restore):
    pinned = dict(line.split("=", 1) for line in
                  (root / "chrome/VERSION").read_text().splitlines() if "=" in line)
    actual = ".".join(pinned[key] for key in ("MAJOR", "MINOR", "BUILD", "PATCH"))
    if actual != version:
        raise ValueError(f"Chromium VERSION is {actual}, expected {version}")
    if not check_layout and git(root, "rev-parse", "HEAD").strip() != revision:
        raise ValueError(f"Chromium HEAD does not match {revision}")

    files = {}
    originals = {}
    for relative, update in changes().items():
        current = (root / relative).read_text(encoding="utf-8")
        original = current if check_layout else git(root, "show", f"HEAD:{relative}")
        updated = update(original)
        if current not in (original, updated):
            raise ValueError(f"refusing to overwrite local changes in {relative}")
        files[relative] = updated
        originals[relative] = original

    header = resource_header()
    if check_layout:
        print(f"Checked {len(files)} Chromium {version} integration anchors and generated WebUI resources.")
        return

    files.update({f"{DEST}/{entry.name}": entry.read_text(encoding="utf-8")
                  for entry in (HERE / "native").iterdir() if entry.is_file()})
    files[f"{DEST}/kernova_resources.h"] = header
    for relative, contents in files.items():
        if relative in originals:
            continue
        target = root / relative
        if target.exists() and target.read_text(encoding="utf-8") != contents:
            raise ValueError(f"refusing to replace a pre-existing file in {relative}")
    if restore:
        for relative in files:
            target = root / relative
            if relative in originals:
                target.write_text(originals[relative], encoding="utf-8", newline="\n")
            elif target.is_file():
                target.unlink()
        print(f"Restored the upstream Chromium {version} source files.")
        return
    for relative, contents in files.items():
        target = root / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(contents, encoding="utf-8", newline="\n")
    print(f"Applied KERNOVA directly to Chromium {version} ({revision}).")


def main():
    pin = json.loads((HERE / "upstream.json").read_text())
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path)
    parser.add_argument("--version", default=pin["version"])
    parser.add_argument("--revision", default=pin["revision"])
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--restore", action="store_true", help="remove only the verified overlay")
    mode.add_argument("--check-layout", action="store_true",
                        help="verify the overlay against an upstream source snapshot without writing")
    args = parser.parse_args()
    if not re.fullmatch(r"[0-9]+(?:\.[0-9]+){3}", args.version):
        parser.error("invalid Chromium version")
    if not re.fullmatch(r"[0-9a-f]{40}", args.revision):
        parser.error("invalid Chromium Git revision")
    try:
        prepare(args.checkout.resolve(), args.revision, args.version, args.check_layout, args.restore)
    except (OSError, ValueError, KeyError, StopIteration, subprocess.CalledProcessError) as error:
        parser.exit(1, f"KERNOVA Chromium overlay: {error}\n")


if __name__ == "__main__":
    main()
