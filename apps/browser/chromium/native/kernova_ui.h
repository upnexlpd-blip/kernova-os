// Copyright 2026 KERNOVA OS contributors. SPDX-License-Identifier: MIT
#ifndef CHROME_BROWSER_UI_WEBUI_KERNOVA_KERNOVA_UI_H_
#define CHROME_BROWSER_UI_WEBUI_KERNOVA_KERNOVA_UI_H_

#include <string_view>

#include "base/memory/weak_ptr.h"
#include "chrome/browser/ui/webui/top_chrome/top_chrome_web_ui_controller.h"
#include "chrome/browser/ui/webui/top_chrome/top_chrome_webui_config.h"
#include "content/public/browser/web_ui_controller.h"
#include "content/public/browser/webui_config.h"

class BrowserWindowInterface;
class Profile;

namespace kernova {

inline constexpr char kNewTabHost[] = "kernova-new-tab";
inline constexpr char kNewTabUrl[] = "chrome://kernova-new-tab/";
inline constexpr char kPanelHost[] = "kernova-panel.top-chrome";
inline constexpr char kPanelUrl[] = "chrome://kernova-panel.top-chrome/";

class NewTabUI : public content::WebUIController {
 public:
  explicit NewTabUI(content::WebUI* web_ui);
  ~NewTabUI() override;
};

inline constexpr char kWidgetsHost[] = "kernova-widgets";

class WidgetsUI : public content::WebUIController {
 public:
  explicit WidgetsUI(content::WebUI* web_ui);
  ~WidgetsUI() override;
  static constexpr std::string_view GetWebUIName() { return "KernovaWidgets"; }
  WEB_UI_CONTROLLER_TYPE_DECL();
};

class WidgetsUIConfig : public content::DefaultWebUIConfig<WidgetsUI> {
 public:
  WidgetsUIConfig();
  bool IsWebUIEnabled(content::BrowserContext* context) override;
};

class NewTabUIConfig : public content::DefaultWebUIConfig<NewTabUI> {
 public:
  NewTabUIConfig();
  bool IsWebUIEnabled(content::BrowserContext* context) override;
};

class PanelUI : public TopChromeWebUIController {
 public:
  explicit PanelUI(content::WebUI* web_ui);
  ~PanelUI() override;
  static constexpr std::string_view GetWebUIName() { return "KernovaPanel"; }
  void SetWindow(base::WeakPtr<BrowserWindowInterface> window);
  BrowserWindowInterface* window() const;

 private:
  base::WeakPtr<BrowserWindowInterface> window_;

  WEB_UI_CONTROLLER_TYPE_DECL();
};

class PanelUIConfig : public DefaultTopChromeWebUIConfig<PanelUI> {
 public:
  PanelUIConfig();
  bool IsWebUIEnabled(content::BrowserContext* context) override;
};

}  // namespace kernova

#endif  // CHROME_BROWSER_UI_WEBUI_KERNOVA_KERNOVA_UI_H_
