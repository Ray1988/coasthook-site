# OnWater v1.0.31 Release Notes

**Release Date:** 2026-12-10  
**iOS:** v1.0.31 (Build 28)  
**Android:** v1.0.31 (versionCode 25)  

## What's New
- **WA Rivers (Live USGS Flows & 24h Rain):** Added a dedicated **Rivers** tab in the Creel Explorer tracking 10 major Washington salmon & steelhead rivers across Puget Sound, Olympic Peninsula, and SW WA (Skykomish, Snohomish, Skagit, Green, Bogachiel, Calawah, Hoh, Cowlitz, Satsop, and Humptulips).
- **Fishability Ranking & 48h Hydrograph:** Rivers are ranked by live CFS flow conditions (`DROPPING · PRIME`, `FISHABLE`, `RISING`, `LOW`, `BLOWN OUT`) with 24-hour flow trend, NWS 24-hour rain probability at the gauge, and a tap-to-inspect 48-hour CFS hydrograph modal with official USGS gauge & WDFW E-Rules links.
- **Compact 3-Tab Creel Switcher:** Refined the Creel Explorer mode switcher (`Salmon` · `Squid` · `Rivers`) for clean single-line layout across all screen sizes.
- **Reliability & Performance:** Added stale-while-revalidate caching, fast USGS OGC fallback, rate-limit hardening, and bounded offline cache fallback.
