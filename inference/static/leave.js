/* Clear and leave (Jonathan, 2026-12-26): "Do we have protections for if a page stays open in history after logging out?"
 *
 * For someone on a shared computer or phone. The button wipes the whole page and opens a neutral one. The page also
 * wipes itself when it is left, so the back button brings back an empty chat, and after IDLE minutes without activity
 * where that is switched on. Wiping everything, not picked parts, means an answer still on its way cannot reappear.
 * It deletes nothing that was saved, and it cannot remove the visit from the browser's history. The page says so.
 * A quick-exit button is a stock pattern on support sites. The same file is used by her own page, the release kit and
 * the public Space. Settings, before this script: window.CODETTE_LEAVE = {idleMinutes: 15, note: "...", before: fn}
 */
(function () {
    const cfg = window.CODETTE_LEAVE || {};
    const NEUTRAL = 'https://www.google.com/';
    const idleMs = (cfg.idleMinutes || 0) * 60000;
    const warnMs = Math.min(60000, idleMs / 4);
    let last = Date.now(), warned = false, done = false;

    const css = document.createElement('style');
    // A bar at the top that stays in view and covers nothing, or inside cfg.mount (her own page's header).
    css.textContent = '#leave-bar{display:flex;flex-wrap:wrap;align-items:center;gap:10px;font:14px/1.4 system-ui,sans-serif}' +
        '#leave-bar.top{position:sticky;top:0;z-index:99999;background:#fff;color:#1c1917;border-bottom:1px solid #78716c;padding:6px 14px}' +
        '#leave-btn{background:#b91c1c;color:#fff;border:0;border-radius:8px;padding:9px 14px;font:600 14px system-ui,sans-serif;cursor:pointer;white-space:nowrap}' +
        '#leave-btn:focus-visible{outline:3px solid #60a5fa;outline-offset:2px}' +
        '#leave-why{max-width:60ch}#leave-why summary{cursor:pointer}#leave-why p{margin:6px 0 2px}' +
        '#leave-say:empty{display:none}#leave-say{font-weight:600;color:#92400e}';

    function wipe(text) {
        done = true;
        document.title = 'Cleared';
        document.body.replaceChildren();
        document.body.style.cssText = 'background:#fff;color:#222;margin:0';
        if (text) {
            const p = document.createElement('p');
            p.id = 'leave-done';
            p.style.cssText = 'font:18px system-ui,sans-serif;padding:40px;color:#222';
            p.textContent = text;
            document.body.append(p);
        }
    }

    function leave() {
        try { if (cfg.before) cfg.before(); } catch (e) { /* leaving matters more */ }
        const framed = window.top !== window;
        wipe(framed ? 'Cleared. Please close this tab.' : '');
        const m = document.createElement('meta');       // do not tell the next page where this was
        m.name = 'referrer'; m.content = 'no-referrer';
        document.head.append(m);
        if (framed) window.open(NEUTRAL, '_blank', 'noopener,noreferrer');   // a framed page may not move the whole tab
        else window.location.replace(NEUTRAL);          // takes this page's place, so Back does not return to it
    }

    function remember(v) { try { sessionStorage.setItem('leave.cleared', v); } catch (e) { /* storage off */ } }

    function active() {
        last = Date.now();
        if (warned) { warned = false; say(''); }
    }

    function say(text) { const el = document.getElementById('leave-say'); if (el) el.textContent = text; }

    function check() {
        if (done || !idleMs) return;
        const quiet = Date.now() - last;
        if (quiet >= idleMs) { remember('1'); wipe(''); window.location.reload(); }
        else if (quiet >= idleMs - warnMs && !warned) {
            warned = true;
            say('No activity for a while. This page will clear itself in about a minute. Move or tap to keep it.');
        }
    }

    function start() {
        document.head.append(css);
        const bar = document.createElement('div');
        bar.id = 'leave-bar';
        bar.innerHTML = '<button id="leave-btn" type="button">Clear and leave</button>' +
            '<details id="leave-why"><summary>What does this clear?</summary><p></p></details><div id="leave-say" role="status"></div>';
        const note = cfg.note || 'It clears this page. It does not remove the visit from your browser history.';
        bar.querySelector('p').textContent = note;
        const mount = cfg.mount && document.querySelector(cfg.mount);
        if (mount) {                                    // in a header there is only room for the button
            bar.querySelector('details').remove();
            bar.querySelector('button').title = note;
            bar.querySelector('button').style.cssText = 'padding:7px 9px;font-size:12px';
            mount.append(bar);
        } else {
            bar.className = 'top';
            document.body.prepend(bar);
        }
        document.getElementById('leave-btn').addEventListener('click', leave);
        try {
            if (sessionStorage.getItem('leave.cleared')) {
                sessionStorage.removeItem('leave.cleared');
                say('This page cleared itself because nobody was using it.');
                setTimeout(() => say(''), 15000);
            }
        } catch (e) { /* storage off */ }
        for (const e of ['pointerdown', 'pointermove', 'keydown', 'input', 'wheel', 'touchstart', 'scroll'])
            document.addEventListener(e, () => { if (!done) { if (Date.now() - last >= idleMs && idleMs) check(); else active(); } },
                { capture: true, passive: true });
        if (idleMs) {
            // An answer arriving counts as activity, so nobody loses one they waited for.
            new MutationObserver(ms => {
                if (ms.some(m => m.target.parentElement && (m.target.closest ? m.target : m.target.parentElement).closest('#transcript,#final,#care')))
                    active();
            }).observe(document.body, { childList: true, subtree: true, characterData: true });
            setInterval(check, Math.min(5000, idleMs / 10));
            document.addEventListener('visibilitychange', () => { if (!document.hidden) check(); });
        }
    }

    window.addEventListener('pagehide', () => { if (!done) wipe(''); });
    window.addEventListener('pageshow', e => { if (e.persisted) window.location.reload(); });
    if (document.body) start(); else document.addEventListener('DOMContentLoaded', start);
})();
