/* CoastHook Cookie-Free First-Party Web Analytics (zero third-party trackers) */
(function () {
  var ENDPOINT = "https://weather-gemini-backend-j4akgfjmya-uc.a.run.app/events/batch";
  var ua = navigator.userAgent || "";
  if (navigator.webdriver || /bot|crawl|spider|slurp|lighthouse|headless|facebookexternalhit|bytespider/i.test(ua)) {
    return;
  }

  var path = (window.location.pathname || "/").slice(0, 58);
  var params = new URLSearchParams(window.location.search || "");
  var utm = params.get("utm_campaign") || params.get("ct") || params.get("src") || "";
  var refHost = "";
  try {
    if (document.referrer) {
      var u = new URL(document.referrer);
      if (u.hostname && u.hostname !== window.location.hostname) refHost = u.hostname;
    }
  } catch (e) {}

  function sendEvents(events) {
    try {
      var body = JSON.stringify({ events: events });
      fetch(ENDPOINT, {
        method: "POST",
        mode: "cors",
        keepalive: true,
        headers: { "Content-Type": "application/json" },
        body: body
      }).catch(function () {});
    } catch (e) {}
  }

  var pageEvent = "tab_view";
  if (/^\/ramps\/[^/]+\//.test(path)) pageEvent = "salmon_ramp_opened";
  else if (/^\/piers\/[^/]+\//.test(path)) pageEvent = "squid_pier_opened";
  else if (/^\/rivers\/[^/]+\//.test(path)) pageEvent = "river_detail_opened";

  var metaParts = ["src=web"];
  if (refHost) metaParts.push("ref=" + refHost.slice(0, 40));
  if (utm) metaParts.push("utm=" + utm.slice(0, 40));

  sendEvents([
    {
      name: pageEvent,
      targetId: ("web:" + path).slice(0, 64),
      targetTitle: (document.title || path).slice(0, 110),
      metadata: metaParts.join(";")
    }
  ]);

  document.addEventListener("click", function (ev) {
    var link = ev.target && ev.target.closest ? ev.target.closest("a[data-store-cta]") : null;
    if (!link) return;
    var store = link.getAttribute("data-store-cta") || "unknown";
    var campaign = link.getAttribute("data-campaign") || "web_cta";
    sendEvents([
      {
        name: "update_banner_action",
        targetId: ("web_cta:" + store + ":" + campaign).slice(0, 64),
        targetTitle: ("Store CTA (" + store + ") from " + path).slice(0, 110),
        metadata: ("store=" + store + ";ct=" + campaign + ";path=" + path + (refHost ? ";ref=" + refHost : "")).slice(0, 180)
      }
    ]);
  });
})();
