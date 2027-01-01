/* CoastHook Cookie-Free First-Party Web Analytics (zero third-party trackers) */
(function () {
  var ENDPOINT = "https://weather-gemini-backend-j4akgfjmya-uc.a.run.app/events/batch";
  var ua = navigator.userAgent || "";
  if (navigator.webdriver || /bot|crawl|spider|slurp|lighthouse|headless|facebookexternalhit|twitterbot|bytespider|applebot/i.test(ua)) {
    return;
  }

  var path = (window.location.pathname || "/").slice(0, 58);
  var params = new URLSearchParams(window.location.search || "");
  var urlCt = (params.get("ct") || params.get("utm_campaign") || params.get("src") || "").replace(/[^a-zA-Z0-9_-]/g, "").slice(0, 40);
  var landingCt = urlCt;
  try {
    if (urlCt) {
      sessionStorage.setItem("ch_landing_ct", urlCt);
    } else {
      landingCt = (sessionStorage.getItem("ch_landing_ct") || "").replace(/[^a-zA-Z0-9_-]/g, "").slice(0, 40);
    }
  } catch (e) {}

  var refHost = "";
  try {
    if (document.referrer) {
      var u = new URL(document.referrer);
      if (u.hostname && u.hostname !== window.location.hostname) refHost = u.hostname.slice(0, 40);
    }
  } catch (e) {}

  function sendEvents(events) {
    try {
      return fetch(ENDPOINT, {
        method: "POST",
        mode: "cors",
        keepalive: true,
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ events: events })
      }).catch(function () {});
    } catch (e) {
      return Promise.resolve();
    }
  }

  var pageEvent = "tab_view";
  var region = "wa";
  var section = "home";
  if (/^\/ramps\/[^/]+\//.test(path)) { pageEvent = "salmon_ramp_opened"; section = "wa_ramp"; }
  else if (/^\/piers\/[^/]+\//.test(path)) { pageEvent = "squid_pier_opened"; section = "wa_pier"; }
  else if (/^\/rivers\/[^/]+\//.test(path)) { pageEvent = "river_detail_opened"; section = "wa_river"; }
  else if (/^\/ramps\/?$/.test(path)) { section = "wa_ramps_hub"; }
  else if (/^\/piers\/?$/.test(path)) { section = "wa_piers_hub"; }
  else if (/^\/rivers\/?$/.test(path)) { section = "wa_rivers_hub"; }
  else if (/^\/(or|ca)\/ramps\/[^/]+\//.test(path)) { region = path.slice(1, 3); pageEvent = "salmon_ramp_opened"; section = region + "_ramp"; }
  else if (/^\/(or|ca)\/piers\/[^/]+\//.test(path)) { region = path.slice(1, 3); pageEvent = "squid_pier_opened"; section = region + "_pier"; }
  else if (/^\/(or|ca)\/rivers\/[^/]+\//.test(path)) { region = path.slice(1, 3); pageEvent = "river_detail_opened"; section = region + "_river"; }
  else if (/^\/or\//.test(path)) { region = "or"; section = "or_dir"; }
  else if (/^\/ca\//.test(path)) { region = "ca"; section = "ca_dir"; }
  else if (/^\/download\/?/.test(path)) { section = "download"; }

  var metaParts = ["src=web", "sec=" + section, "reg=" + region];
  if (refHost) metaParts.push("ref=" + refHost);
  if (landingCt) metaParts.push("lct=" + landingCt);

  var pageViewPromise = sendEvents([
    {
      name: pageEvent,
      targetId: ("web:" + path).slice(0, 64),
      targetTitle: (document.title || path).slice(0, 110),
      metadata: metaParts.join(";").slice(0, 180)
    }
  ]);

  window.__CH_ANALYTICS = {
    sendEvents: sendEvents,
    pageViewPromise: pageViewPromise,
    landingCt: landingCt
  };

  document.addEventListener("click", function (ev) {
    var link = ev.target && ev.target.closest ? ev.target.closest("a[data-store-cta]") : null;
    if (!link) return;
    var store = link.getAttribute("data-store-cta") || "unknown";
    var ctaCampaign = link.getAttribute("data-campaign") || "web_cta";
    var clickMeta = [
      "src=web",
      "store=" + store,
      "ct=" + ctaCampaign,
      "sec=" + section,
      "reg=" + region,
      "path=" + path
    ];
    if (landingCt) clickMeta.push("lct=" + landingCt);
    if (refHost) clickMeta.push("ref=" + refHost);
    sendEvents([
      {
        name: "update_banner_action",
        targetId: ("web_cta:" + store + ":" + ctaCampaign).slice(0, 64),
        targetTitle: ("Web Store CTA (" + store + ") from " + path).slice(0, 110),
        metadata: clickMeta.join(";").slice(0, 180)
      }
    ]);
  });
})();
