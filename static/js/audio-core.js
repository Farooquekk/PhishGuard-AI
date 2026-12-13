/**
 * Shared Web Audio context for both sound effects (sound.js) and ambient
 * background music (music.js). Centralized here because:
 *  1. Browsers cap how many AudioContexts a page may create - one shared
 *     context avoids ever hitting that limit.
 *  2. Autoplay policy: a fresh AudioContext starts SUSPENDED until resumed
 *     inside a real user gesture (click/keydown/touch). Sound silently does
 *     nothing if you never resume it - this was the actual cause of "no
 *     sound at all" even though nothing errored. We attach one resume
 *     listener here, site-wide, so every sound/music call benefits.
 */
(function () {
  let ctx = null;

  function getContext() {
    if (ctx) return ctx;
    try {
      ctx = new (window.AudioContext || window.webkitAudioContext)();
    } catch (err) {
      ctx = null;
    }
    return ctx;
  }

  function unlock() {
    const c = getContext();
    if (c && c.state === "suspended") {
      c.resume().catch(function () { /* ignore - will retry on next gesture */ });
    }
  }

  ["click", "keydown", "touchstart"].forEach(function (evt) {
    document.addEventListener(evt, unlock, { passive: true });
  });

  window.pgAudioCore = { getContext: getContext, unlock: unlock };
})();
