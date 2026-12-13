/**
 * Short synthesized sound effects (click, correct/wrong, success chime).
 * Uses the shared AudioContext from audio-core.js so it benefits from the
 * same autoplay-unlock handling - see audio-core.js for why that matters.
 */
(function () {
  function isMuted() {
    try {
      return localStorage.getItem("pg-sound-muted") === "true";
    } catch (err) {
      return false;
    }
  }

  function setMuted(muted) {
    try {
      localStorage.setItem("pg-sound-muted", String(muted));
    } catch (err) { /* storage unavailable, mute state just won't persist */ }
  }

  function tone(freq, duration, type, volume, delaySec) {
    if (isMuted()) return;
    const ctx = window.pgAudioCore && window.pgAudioCore.getContext();
    if (!ctx) return;
    window.pgAudioCore.unlock();

    const delay = delaySec || 0;
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();

    osc.type = type || "sine";
    osc.frequency.value = freq;

    const startAt = ctx.currentTime + delay;
    gain.gain.setValueAtTime(0.0001, startAt);
    gain.gain.linearRampToValueAtTime(volume, startAt + 0.01);
    gain.gain.exponentialRampToValueAtTime(0.0001, startAt + duration);

    osc.connect(gain);
    gain.connect(ctx.destination);
    osc.start(startAt);
    osc.stop(startAt + duration + 0.02);
  }

  window.pgSound = {
    click: function () { tone(640, 0.06, "sine", 0.05); },
    toggle: function () { tone(520, 0.08, "triangle", 0.06); },
    correct: function () { tone(880, 0.12, "sine", 0.07); },
    wrong: function () { tone(200, 0.16, "sawtooth", 0.045); },
    success: function () {
      tone(523.25, 0.14, "sine", 0.08, 0);
      tone(659.25, 0.14, "sine", 0.08, 0.11);
      tone(783.99, 0.22, "sine", 0.09, 0.22);
    },
    isMuted: isMuted,
    toggleMute: function () {
      const next = !isMuted();
      setMuted(next);
      return next;
    },
  };
})();
