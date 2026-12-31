# CoastHook v1.0.42 Release Notes (iOS Build 39 / Android versionCode 36)

**Release Date:** December 18, 2026  
**Git Tag:** `release/v1.0.42`

## Summary
- **Cleaner Squid Pier Cards:** Moved the **NEAR YOU** pill into the pier subtitle row with overflow protection so pier names, shelter badges, and location labels stay cleanly separated on smaller screens.
- **Compact Text-Only Feed Cards:** Added a shared compact footer height (`44 px`) across `MasonryReportCard` and `MasonryFeed` so text-only catch reports without photos or lures eliminate dead vertical space.
- **Troll HUD Status-Bar Clipping:** Moved top safe-area padding onto the outer `#0F172A` container in `TrollAssistantScreen` so scrolled cards clip neatly below the status bar.
- **Reliable Android Bundle Builds:** Tracked `package.json`, `package-lock.json`, `app.json`, `.env*`, Babel, Metro, and TypeScript config files as optional inputs on Android `BundleHermesCTask` so version and config updates never ship a stale JS bundle.

## Google Play What's New (en-US, <= 500 chars)
```
• Cleaner Squid Pier cards: Moved the Near You badge into the subtitle row so pier titles and badges never overlap
• Tighter Catch Feed layout: Compact text-only report card footers remove extra blank space for faster browsing
• Troll HUD polish: Scrolled cards now clip cleanly below the status bar on iOS and Android
• Reliable Android updates: Bundle build inputs now track version and config changes every release
```

## App Store Connect Promotional Text (en-US, <= 170 chars)
```
Cleaner Puget Sound squid pier cards with zero badge overlap, tighter text-only catch feed cards, crisp Troll HUD status-bar clipping, and smoother browsing.
```

## App Store Connect What's New (en-US)
```
CoastHook v1.0.42 delivers crisp UI polish across Squid Piers, the Catch Feed, and the Troll HUD:

• Cleaner Squid Pier Cards: Moved the "NEAR YOU" badge into the pier subtitle row so pier names, shelter badges, and distance cues stay cleanly aligned with zero overlap on every screen size.
• Tighter Catch Feed Layout: Text-only catch report cards now use a compact footer height, eliminating extra blank space so you can scan more Puget Sound reports at a glance.
• Troll HUD Status-Bar Clipping: Scrolled cards now clip neatly below the safe-area status bar on iOS and Android for cleaner readability underway.
• Build & Release Reliability: Improved Android release bundle tracking so version and configuration updates are always picked up cleanly.
```
