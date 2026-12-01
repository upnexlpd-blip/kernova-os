// Copyright 2026 KERNOVA OS contributors. SPDX-License-Identifier: MIT
#include "chrome/browser/ui/webui/kernova/kernova_toolbar.h"

#include <utility>

#include "base/functional/bind.h"
#include "base/functional/callback.h"
#include "chrome/browser/ui/browser_window/public/browser_window_interface.h"
#include "chrome/browser/ui/side_panel/side_panel_entry.h"
#include "chrome/browser/ui/side_panel/side_panel_entry_scope.h"
#include "chrome/browser/ui/side_panel/side_panel_registry.h"
#include "chrome/browser/ui/side_panel/side_panel_ui.h"
#include "chrome/browser/ui/views/side_panel/side_panel_web_ui_view.h"
#include "chrome/browser/ui/webui/kernova/kernova_ui.h"
#include "chrome/browser/ui/webui/top_chrome/webui_contents_wrapper.h"
#include "chrome/grit/generated_resources.h"
#include "third_party/skia/include/core/SkColor.h"
#include "ui/base/metadata/metadata_impl_macros.h"
#include "ui/base/ui_base_types.h"
#include "ui/views/controls/button/md_text_button.h"
#include "url/gurl.h"

using SidePanelWebUIViewT_KernovaPanelUI = SidePanelWebUIViewT<kernova::PanelUI>;
BEGIN_TEMPLATE_METADATA(SidePanelWebUIViewT_KernovaPanelUI, SidePanelWebUIViewT)
END_METADATA

namespace kernova {
namespace {

std::unique_ptr<views::View> CreatePanel(SidePanelEntryScope& scope) {
  BrowserWindowInterface& window = scope.GetBrowserWindowInterface();
  auto wrapper = std::make_unique<WebUIContentsWrapperT<PanelUI>>(
      GURL(kPanelUrl), window.GetProfile(), IDS_KERNOVA_PANEL_TITLE,
      /*esc_closes_ui=*/false);
  wrapper->GetWebUIController()->SetWindow(window.GetWeakPtr());
  return std::make_unique<SidePanelWebUIViewT<PanelUI>>(
      scope, base::RepeatingClosure(),
      base::BindRepeating(
          [](base::WeakPtr<BrowserWindowInterface> embedded_window) {
            if (embedded_window) {
              if (auto* panel = SidePanelUI::From(embedded_window.get())) {
                panel->Close();
              }
            }
          },
          window.GetWeakPtr()),
      std::move(wrapper));
}

void TogglePanel(base::WeakPtr<BrowserWindowInterface> browser) {
  if (!browser) {
    return;
  }
  auto* registry = SidePanelRegistry::From(browser.get());
  auto* panel = SidePanelUI::From(browser.get());
  if (!registry || !panel) {
    return;
  }
  const SidePanelEntry::Key key(SidePanelEntryId::kKernova);
  if (panel->IsSidePanelEntryShowing(key)) {
    panel->Close();
    return;
  }
  if (!registry->GetEntryForKey(key)) {
    auto entry = std::make_unique<SidePanelEntry>(
        key, base::BindRepeating(&CreatePanel),
        base::BindRepeating([] { return 380; }));
    // The KERNOVA toolbar button and WebUI header already provide these controls.
    entry->set_should_show_ephemerally_in_toolbar(false);
    entry->set_should_show_header(false);
    registry->Register(std::move(entry));
  }
  panel->Show(key);
}

}  // namespace

std::unique_ptr<views::View> CreateAskButton(BrowserWindowInterface& browser) {
  auto button = std::make_unique<views::MdTextButton>(
      base::BindRepeating(&TogglePanel, browser.GetWeakPtr()), u"✦ Ask AI");
  button->SetStyle(ui::ButtonStyle::kTonal);
  button->SetBgColorOverrideDeprecated(SkColorSetRGB(221, 239, 226));
  button->SetTextColor(views::Button::STATE_NORMAL, SkColorSetRGB(22, 69, 49));
  button->SetTextColor(views::Button::STATE_HOVERED, SkColorSetRGB(22, 69, 49));
  button->SetTextColor(views::Button::STATE_PRESSED, SkColorSetRGB(22, 69, 49));
  button->SetTooltipText(u"Open the KERNOVA local AI sidebar");
  return button;
}

}  // namespace kernova
