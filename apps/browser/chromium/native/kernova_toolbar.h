// Copyright 2026 KERNOVA OS contributors. SPDX-License-Identifier: MIT
#ifndef CHROME_BROWSER_UI_WEBUI_KERNOVA_KERNOVA_TOOLBAR_H_
#define CHROME_BROWSER_UI_WEBUI_KERNOVA_KERNOVA_TOOLBAR_H_

#include <memory>

class BrowserWindowInterface;
namespace views {
class View;
}

namespace kernova {
std::unique_ptr<views::View> CreateAskButton(BrowserWindowInterface& browser);
}  // namespace kernova

#endif  // CHROME_BROWSER_UI_WEBUI_KERNOVA_KERNOVA_TOOLBAR_H_
