// Copyright 2026 KERNOVA OS contributors. SPDX-License-Identifier: MIT
#include "chrome/browser/ui/webui/kernova/kernova_widgets_dock.h"

#include "base/functional/bind.h"
#include "base/memory/raw_ptr.h"
#include "third_party/skia/include/core/SkColor.h"
#include "ui/base/metadata/metadata_impl_macros.h"
#include "ui/base/mojom/menu_source_type.mojom.h"
#include "ui/menus/simple_menu_model.h"
#include "ui/views/controls/button/md_text_button.h"
#include "ui/views/controls/menu/menu_runner.h"
#include "ui/views/controls/webview/web_contents_set_background_color.h"
#include "url/gurl.h"

namespace kernova {
namespace {

constexpr int kWidgetsDockId = 0x4b45524e;

class WidgetsMenu : public views::MdTextButton,
                    public ui::SimpleMenuModel::Delegate {
 public:
  WidgetsMenu(content::BrowserContext* context, views::View& browser)
      : views::MdTextButton(
            base::BindRepeating(&WidgetsMenu::Open, base::Unretained(this)),
            u"Widgets"),
        browser_(&browser),
        context_(context) {
    SetTooltipText(u"Choose where browser widgets are shown");
  }

 private:
  void Open() {
    if (runner_ && runner_->IsRunning()) {
      return;
    }
    runner_.reset();
    model_ = std::make_unique<ui::SimpleMenuModel>(this);
    model_->AddRadioItem(static_cast<int>(DockPosition::kTop),
                         u"Below address bar", 1);
    model_->AddRadioItem(static_cast<int>(DockPosition::kLeft), u"Left side", 1);
    model_->AddRadioItem(static_cast<int>(DockPosition::kRight), u"Right side", 1);
    model_->AddSeparator(ui::NORMAL_SEPARATOR);
    model_->AddRadioItem(static_cast<int>(DockPosition::kHidden), u"Hide", 1);
    runner_ = std::make_unique<views::MenuRunner>(
        model_.get(), views::MenuRunner::HAS_MNEMONICS);
    runner_->RunMenuAt(GetWidget(), nullptr, GetBoundsInScreen(),
                       views::MenuAnchorPosition::kTopLeft,
                       ui::mojom::MenuSourceType::kNone);
  }

  bool IsCommandIdChecked(int command_id) const override {
    const WidgetsDock* dock = WidgetsDock::Find(*browser_);
    return command_id ==
           static_cast<int>(dock ? dock->dock_position() : DockPosition::kHidden);
  }

  void ExecuteCommand(int command_id, int event_flags) override {
    const auto position = static_cast<DockPosition>(command_id);
    auto* dock = WidgetsDock::Find(*browser_);
    if (!dock && position != DockPosition::kHidden) {
      dock = browser_->AddChildView(std::make_unique<WidgetsDock>(context_));
    }
    if (dock) {
      dock->SetDockPosition(position);
      browser_->InvalidateLayout();
    }
  }

  const raw_ptr<views::View> browser_;
  const raw_ptr<content::BrowserContext> context_;
  std::unique_ptr<ui::SimpleMenuModel> model_;
  std::unique_ptr<views::MenuRunner> runner_;
};

}  // namespace

WidgetsDock::WidgetsDock(content::BrowserContext* context)
    : views::WebView(context) {
  SetID(kWidgetsDockId);
  LoadInitialURL(GURL("chrome://kernova-widgets/"));
  views::WebContentsSetBackgroundColor::CreateForWebContentsWithColor(
      GetWebContents(), SK_ColorTRANSPARENT);
}

WidgetsDock::~WidgetsDock() = default;

BEGIN_METADATA(WidgetsDock)
END_METADATA

WidgetsDock* WidgetsDock::Find(views::View& browser) {
  return static_cast<WidgetsDock*>(browser.GetViewByID(kWidgetsDockId));
}

void WidgetsDock::SetDockPosition(DockPosition position) {
  dock_position_ = position;
  SetVisible(position != DockPosition::kHidden);
}

std::unique_ptr<views::View> CreateWidgetsButton(content::BrowserContext* context,
                                                views::View& browser) {
  return std::make_unique<WidgetsMenu>(context, browser);
}

}  // namespace kernova
