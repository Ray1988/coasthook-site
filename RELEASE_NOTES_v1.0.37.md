# CoastHook v1.0.37 Release Notes (iOS Build 34 / Android versionCode 31)

**Release Date:** December 15, 2026  
**Git Tag:** `release/v1.0.37`

## Summary
- **Zero-Login Push Alerts (`X-Install-Id`):** Anglers can enable Weekend Squid Window, 6:30 PM Evening Bite Brief, and WDFW emergency closure alerts without creating an account. Preferences persist on-device and transfer automatically upon sign-in (with ownership verification).
- **All 16 Verified Puget Sound Squid Piers:** Added Mukilteo, Kingston, Illahee, Waterman, Harper, Redondo, and Point Defiance to push alert pickers and backend normalization, excluded daytime-only piers from night-shelter area counts, unclipped the night-sky strip, and pinned alert modal CTAs cleanly above the bottom safe area.
- **Planner-First Default Tab:** App now opens directly to the Puget Sound Planner Hub (WDFW Creel, Squid Piers, and WA River Flows).
- **Cleaner Troll HUD Speed Coaching:** Removed confusing `'Cross-current too strong'` messaging and fixed the zero-delta strong-current edge case.
- **Lighter & Hardened Runtime:** Removed legacy speech-recognition dependency (`@react-native-voice/voice` / `NSSpeechRecognitionUsageDescription`), hardened `/notifications/**` rate limiting and real-IP capture behind Cloud Run, and eliminated push opt-in and sign-out concurrency races.

## Google Play What's New (en-US, <= 500 chars)
```
• No-login push alerts: Enable Squid Window, Evening Bite Brief & WDFW closure alerts without an account (syncs if you sign in later)
• All 16 Puget Sound squid piers now selectable for alerts, with an unclipped night-sky strip & pinned alert buttons
• Planner opens first for instant access to WDFW Creel, Squid Piers & WA Rivers
• Cleaner Troll HUD speed coaching & lighter app after removing unused speech recognition
```

## App Store Connect Promotional Text (en-US, <= 170 chars)
```
Zero-login Puget Sound squid pier, evening bite & WDFW closure alerts across all 16 verified piers—plus instant Planner launch and cleaner Troll HUD speed coaching.
```

## App Store Connect What's New (en-US)
```
CoastHook v1.0.37 brings zero-login fishing alerts, full 16-pier alert coverage, and cleaner on-water coaching:

• Zero-Login Push Alerts: Turn on Weekend Squid Window, 6:30 PM Evening Bite Brief, and WDFW emergency closure alerts without creating an account. Your preferences stay saved on your device and transfer automatically if you sign in later.
• All 16 Verified Puget Sound Squid Piers: Pick any of the 16 Puget Sound piers (including Mukilteo, Kingston, Illahee, Waterman, Harper, Redondo, and Point Defiance) for pier alerts, with accurate night-shelter counts and an unclipped dusk/moon/weather strip.
• Planner-First Launch: Opens straight to the Puget Sound Planner Hub for instant access to WDFW Creel, Squid Piers, and live WA River hydrographs.
• Cleaner Troll HUD Speed Coaching: Removed confusing cross-current jargon from the speed coach so GPS targets stay clear at a glance.
• Lighter & More Reliable: Removed the unused speech-recognition dependency and hardened alert sync and sign-out reliability.
```
