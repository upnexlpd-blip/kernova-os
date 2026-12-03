// Copyright 2026 KERNOVA OS contributors. SPDX-License-Identifier: MIT
#ifndef CHROME_BROWSER_UI_WEBUI_KERNOVA_KERNOVA_WIDGETS_DOCK_H_
#define CHROME_BROWSER_UI_WEBUI_KERNOVA_KERNOVA_WIDGETS_DOCK_H_

#include <memory>

#include "ui/views/controls/webview/webview.h"

namespace kernova {

enum class DockPosition { kHidden, kTop, kLeft, kRight };

class WidgetsDock : public views::WebView {
  METADATA_HEADER(WidgetsDock, views::WebView)

 public:
  explicit WidgetsDock(content::BrowserContext* context);
  ~WidgetsDock() override;

  static WidgetsDock* Find(views::View& browser);
  void SetDockPosition(DockPosition position);
  DockPosition dock_position() const { return dock_position_; }

 private:
  DockPosition dock_position_ = DockPosition::kHidden;
};

std::unique_ptr<views::View> CreateWidgetsButton(content::BrowserContext* context,
                                                views::View& browser);
}  // namespace kernova

#endif  // CHROME_BROWSER_UI_WEBUI_KERNOVA_KERNOVA_WIDGETS_DOCK_H_
