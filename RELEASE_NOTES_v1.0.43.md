# CoastHook v1.0.43 Release Notes (iOS Build 40 / Android versionCode 37)

**Release Date:** December 19, 2026  
**Git Tag:** `release/v1.0.43`

## Summary
- **133 Local WA NOAA Harmonic Current Stations:** Upgraded `/noaa/current` across Puget Sound, Hood Canal, San Juan Islands, and the Strait of Juan de Fuca (`PUG1501`–`PUG1742`) so Troll HUD locks onto the exact local headland/channel harmonic current station instead of falling back to Rich Passage.
- **3-Hour Prime Salmon Slack Bite Window (`±90m`):** Updated `computeBiteWindow` for Salmon and Lingcod to `[slack - 90m, slack + 90m]` (`1h before · 1h slack · 1h after`).
- **Seamless Station Switching Underway & On Wake:** Added foreground `AppState -> active` GPS polling and 15-second cell-dead-zone `/noaa/current` relocation retry in `AppContext` so driving to a launch or boating past headlands immediately updates the local harmonic station.

## Google Play What's New (en-US, <= 500 chars)
```
• Hyper-local Puget Sound tidal currents: Troll HUD now tracks 133 official WA NOAA harmonic stations across Puget Sound, Hood Canal, San Juans, and the Strait
• 3-hour Prime Salmon Bite Window: Expanded slack-turn bite tracking to 1h before, 1h slack, and 1h after current change
• Reliable station switching underway: Instant GPS refresh when unlocking at the launch or recovering from brief marine cell drops
```

## App Store Connect Promotional Text (en-US, <= 170 chars)
```
Hyper-local Puget Sound & Strait tidal currents across 133 official NOAA harmonic stations, 3-hour salmon slack bite windows, and seamless station switching underway.
```

## App Store Connect What's New (en-US)
```
CoastHook v1.0.43 upgrades Troll HUD tidal current accuracy and bite-window tracking across Washington waters:

• 133 Official WA NOAA Harmonic Current Stations: Troll HUD now locks onto the nearest local harmonic current station across Puget Sound, Hood Canal, the San Juan Islands, and the Strait of Juan de Fuca as you move (~1-mile auto-refresh).
• 3-Hour Prime Salmon Bite Window: Salmon and Lingcod slack-turn tracking now spans 1 hour before slack, the 1-hour slack phase, and 1 hour of the new push (±90 minutes around slack).
• Instant Station Refresh at the Ramp & Underway: Unlocking your phone at the launch or passing through a brief marine cell drop now automatically refreshes your local GPS current station.
```
