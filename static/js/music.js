/**
 * Looping ambient background music for scenario/quiz pages, using real mp3
 * files (see static/audio/README.md for expected filenames). Uses two
 * <audio> elements so switching tracks can crossfade instead of hard-cutting.
 *
 * If a file is missing or fails to load, it fails silently (a console
 * warning, nothing breaks the page) and the next scheduled switch just
 * tries the following track.
 */
(function () {
    const FADE_MS = 1200;
  const MUSIC_VOLUME = 0.35; // background level, deliberately subtle

  const BASE = (document.body && document.body.dataset.audioBase) || "/static/audio/";
  const TRACK_PATHS = ["track1.mp3", "track2.mp3", "track3.mp3", "track4.mp3"].map(function (f) { return BASE + f; });

  let players = null; // [audioA, audioB]
  let activeIndex = 0; // which of players[] is currently the audible one
  let trackIndex = 0;
  let playing = false;
  let switchTimer = null;

  function isMuted() {
    try {
      return localStorage.getItem("pg-music-muted") === "true";
    } catch (err) {
      return false;
    }
  }

  function setMuted(muted) {
    try {
      localStorage.setItem("pg-music-muted", String(muted));
    } catch (err) { /* storage unavailable, preference just won't persist */ }
  }

  function ensurePlayers() {
    if (players) return;
    players = [0, 1].map(function () {
      const audio = new Audio();
      audio.preload = "none"; // nothing downloads until the player presses play
      audio.loop = false;
      audio.addEventListener("ended", function () { if (audio === players[activeIndex]) advanceTrack(); });
      audio.volume = 0;
      return audio;
    });
  }

  function fadeTo(audio, targetVolume, ms) {
    clearInterval(audio._pgFadeTimer);
    const steps = 24;
    const stepMs = ms / steps;
    const startVolume = audio.volume;
    const delta = (targetVolume - startVolume) / steps;
    let count = 0;

    audio._pgFadeTimer = setInterval(function () {
      count += 1;
      audio.volume = Math.max(0, Math.min(1, startVolume + delta * count));
      if (count >= steps) {
        clearInterval(audio._pgFadeTimer);
        if (targetVolume === 0) audio.pause();
      }
    }, stepMs);
  }

  function playCurrentTrack() {
    ensurePlayers();
    const path = TRACK_PATHS[trackIndex];
    if (!path) return;

    const incoming = players[1 - activeIndex];
    const outgoing = players[activeIndex];

    incoming.src = path;
    incoming.currentTime = 0;
    const playPromise = incoming.play();
    if (playPromise && playPromise.catch) {
      playPromise.catch(function (err) {
        console.warn("Background music track failed to play (" + path + "):", err.message);
      });
    }

    fadeTo(incoming, MUSIC_VOLUME, FADE_MS);
    fadeTo(outgoing, 0, FADE_MS);
    activeIndex = 1 - activeIndex;
  }

  function advanceTrack() {
    if (!playing || isMuted()) return;
    trackIndex = (trackIndex + 1) % TRACK_PATHS.length;
    playCurrentTrack();
  }

  function start() {
    if (playing || isMuted() || TRACK_PATHS.length === 0) return;
    playing = true;
    playCurrentTrack();
  }

  function stop() {
    playing = false;
    if (switchTimer) clearInterval(switchTimer);
    if (players) players.forEach(function (audio) { fadeTo(audio, 0, 400); });
  }

  function toggle() {
    if (playing) {
      stop();
      setMuted(true);
      return false;
    }
    setMuted(false);
    start();
    return true;
  }

  window.pgMusic = {
    start: start,
    stop: stop,
    toggle: toggle,
    isMuted: isMuted,
    isPlaying: function () { return playing; },
  };
})();
