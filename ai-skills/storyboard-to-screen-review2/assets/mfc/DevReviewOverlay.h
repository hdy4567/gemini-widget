// DevReviewOverlay.h - Figma-style click-to-review for MFC / Win32 apps. DEBUG ONLY.
// Skill: storyboard-to-screen-review2 v3.0.0. Copy DevReviewOverlay.h/.cpp verbatim (ASCII only).
//
// Install once on the UI thread after the main window exists, e.g. at the end of
// CWinApp::InitInstance (MFC) or before the message loop (Win32):
//
//     #ifdef _DEBUG
//     #include "DevReview/DevReviewOverlay.h"   // after pch.h / stdafx.h
//     #endif
//     ...
//     #ifdef _DEBUG
//     DevReview::Install();
//     #endif
//
// Use: Ctrl+Alt+Shift+R toggles review mode -> click a control -> comment (Ctrl+Enter saves) -> Esc leaves.
// Ctrl+Alt+Shift+L toggles spec labels (ID + label from <project>/.review/spec-map.tsv) on the app's controls.
// Pins: clipboard (Markdown) + <project>/.review/pins.md and pins.jsonl.
// Spec ID slot: resource.h symbol IDC_SCR01_BTN_SUBMIT (dialogs IDD_SCR01_...).
// Build: DevReviewOverlay.cpp uses "Not Using Precompiled Headers" and is excluded from Release
// (vcxproj snippet in references/adapter-mfc.md). C++ uses _DEBUG, not DEBUG.
// Release-scan marker: VISUAL_REVIEW_OVERLAY_SENTINEL
#pragma once
#ifdef _DEBUG
#include <windows.h>

namespace DevReview
{
    // resourceHeader: optional path(s) to resource.h, separated by ';'. When null, the overlay uses
    // the DEV_REVIEW_RESOURCE_H environment variable, else searches resource.h upward from the exe folder.
    void Install(const wchar_t* resourceHeader = nullptr);
    void Uninstall();
    bool IsActive();
    void Toggle();

    // Optional: for windows that draw their own items (CView::OnDraw, owner-draw lists, charts).
    // When ptClient (client coordinates of hwnd) hits a drawn item, copy its spec ID (e.g. L"SCR03-CHT-SALES")
    // into id, set rcItem (client coordinates) and return true. Return false to use the window itself.
    typedef bool (*CustomHitTestFn)(HWND hwnd, POINT ptClient, wchar_t* id, int idChars, RECT* rcItem);
    void SetCustomHitTest(CustomHitTestFn fn);

    // Spec label view (Ctrl+Alt+Shift+L, independent of review mode): every visible control whose own
    // resource.h name is a spec ID gets an "ID . label" tag from <project>/.review/spec-map.tsv
    // (or the DEV_REVIEW_SPEC_MAP file). Click-through; refreshed at most twice per second while on.
    void ToggleLabels();
    bool LabelsVisible();
}
#endif
