import sys
import tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
INDEX_URI = (ROOT / "index.html").as_uri()


def ensure_temp():
    scratch = Path(tempfile.gettempdir())
    if not scratch.exists():
        scratch.mkdir(parents=True, exist_ok=True)


def dismiss_interrupters(pg):
    pg.add_init_script(
        """
        setInterval(() => {
            const x = document.querySelector('#modal:not(.hide) [data-pq="-1"]');
            if (x) x.click();
            const tg = document.querySelector('#modal:not(.hide)');
            if (tg && /Guia rápido/.test(tg.textContent)) {
                const c = tg.querySelector('[data-a="close"]');
                if (c) c.click();
            }
        }, 100);
        """
    )


def run_suite():
    ensure_temp()
    errors = []
    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=True,
            args=["--disable-gpu", "--no-sandbox", "--autoplay-policy=no-user-gesture-required"],
        )
        for mode, vp in [("desktop", {"width": 1280, "height": 900}), ("mobile", {"width": 390, "height": 844})]:
            ctx = browser.new_context(viewport=vp, has_touch=(mode == "mobile"))
            dismiss_interrupters(ctx)
            pg = ctx.new_page()
            pg.on(
                "pageerror",
                lambda e, current_mode=mode: errors.append(f"{current_mode} pageerror: {e}"),
            )
            pg.on(
                "console",
                lambda m, current_mode=mode: errors.append(f"{current_mode} console.error: {m.text}")
                if m.type == "error" and "ERR_NAME_NOT_RESOLVED" not in m.text
                else None,
            )

            pg.goto(INDEX_URI)
            pg.click("#sGo")
            pg.wait_for_timeout(250)

            # 1. Advance to first match and test live stamina, live tactics (temp vs keep), and batch subs
            pg.evaluate(
                """() => {
                    const T = __T;
                    let k = 0;
                    while (!T.curUF() && k++ < 200) T.advance();
                    document.querySelector('#modal').classList.add('hide');
                    T.render();
                }"""
            )
            pg.click('[data-a="play"]')
            pg.wait_for_timeout(600)

            for visual in ("iso", "arcade", "tv"):
                pg.select_option("#mVisual", visual)
                visual_state = pg.evaluate(
                    """() => ({
                        mode: document.querySelector('#match').dataset.visual,
                        transform: getComputedStyle(document.querySelector('#cv')).transform,
                        filter: getComputedStyle(document.querySelector('#cv')).filter,
                    })"""
                )
                assert visual_state["mode"] == visual, f"Visual mode did not switch to {visual}: {visual_state}"
                if visual == "iso":
                    assert visual_state["transform"] != "none", f"Isometric view transform missing: {visual_state}"
                if visual == "arcade":
                    assert "saturate" in visual_state["filter"], f"Arcade color treatment missing: {visual_state}"
                if mode == "mobile":
                    horizontal_overflow = pg.evaluate("() => document.documentElement.scrollWidth > window.innerWidth")
                    assert not horizontal_overflow, f"{visual} mode causes horizontal overflow on mobile"

            audio_pg = ctx.new_page()
            audio_pg.on(
                "pageerror",
                lambda e, current_mode=mode: errors.append(f"{current_mode} audio pageerror: {e}"),
            )
            audio_pg.goto(INDEX_URI)
            audio_pg.wait_for_function("() => typeof __T !== 'undefined'")
            speech = audio_pg.evaluate(
                """() => {
                    const T = __T, spoken = [], oldNar = T.G.nar;
                    const oldSpeech = Object.getOwnPropertyDescriptor(window, 'speechSynthesis');
                    const oldUtterance = window.SpeechSynthesisUtterance;
                    Object.defineProperty(window, 'speechSynthesis', {
                        configurable: true,
                        value: { speaking: false, pending: false, getVoices: () => [], cancel() {}, speak: u => spoken.push({
                            text: u.text, rate: u.rate, pitch: u.pitch
                        }) }
                    });
                    window.SpeechSynthesisUtterance = function (text) { this.text = text; };
                    try {
                        T.G.nar = { v: 2, st: 'cla', vol: 1 };
                        T.nzGoal('GOL! Um belo gol do atacante.', 'cla');
                        return spoken;
                    } finally {
                        T.G.nar = oldNar;
                        if (oldSpeech) Object.defineProperty(window, 'speechSynthesis', oldSpeech);
                        else delete window.speechSynthesis;
                        window.SpeechSynthesisUtterance = oldUtterance;
                    }
                }"""
            )
            assert len(speech) == 1, f"Goal call should be one natural utterance, got {speech}"
            assert "gol" in speech[0]["text"].lower() and "atacante" in speech[0]["text"].lower(), f"Goal details missing: {speech}"
            assert 0.9 <= speech[0]["rate"] <= 1.16, f"Goal delivery rate is too extreme: {speech}"
            assert 0.94 <= speech[0]["pitch"] <= 1.18, f"Goal delivery pitch is too extreme: {speech}"

            neural = audio_pg.evaluate(
                """async () => {
                    const T = __T, oldNar = T.G.nar, oldFetch = window.fetch, oldAudio = window.Audio;
                    const oldUtterance = window.SpeechSynthesisUtterance;
                    const requests = [];
                    let plays = 0, fakeAudio;
                    window.fetch = async (url, options) => {
                        requests.push({ url: String(url), options });
                        return new Response(new Blob([new Uint8Array([1, 2, 3])], { type: 'audio/mpeg' }));
                    };
                    window.Audio = function (src) {
                        fakeAudio = this;
                        this.src = src;
                        this.volume = 1;
                        this.paused = true;
                        this.play = async () => { plays++; this.paused = false; };
                        this.pause = () => { this.paused = true; };
                        this.removeAttribute = () => {};
                        this.load = () => {};
                    };
                    try {
                        T.G.nar = { v: 2, st: 'cla', vol: 1, engine: 'neural', api: 'https://worker.example/tts' };
                        await T.nzCloudSpeak('Teste neural', 1, 1);
                        T.nzCloudStop();
                        window.SpeechSynthesisUtterance = undefined;
                        T.nzAfterSay('Golaço! GOL!', 1, () => {});
                        await new Promise(resolve => setTimeout(resolve, 10));
                        const result = {
                            url: requests[0].url,
                            method: requests[0].options.method,
                            text: JSON.parse(requests[0].options.body).text,
                            goalText: requests[1] && JSON.parse(requests[1].options.body).text,
                            plays,
                            volume: fakeAudio.volume,
                        };
                        T.nzCloudStop();
                        result.stopped = fakeAudio.paused;
                        return result;
                    } finally {
                        T.nzCloudStop();
                        T.G.nar = oldNar;
                        window.fetch = oldFetch;
                        window.Audio = oldAudio;
                        window.SpeechSynthesisUtterance = oldUtterance;
                    }
                }"""
            )
            assert neural["url"] == "https://worker.example/tts" and neural["method"] == "POST", (
                f"Neural narration did not use the configured Worker endpoint: {neural}"
            )
            assert neural["text"] == "Teste neural", (
                f"Neural narration did not send and play the generated audio: {neural}"
            )
            assert neural["goalText"] and "gol!" in neural["goalText"].lower() and neural["plays"] == 2, (
                f"Goal narration should use neural voice even when device speech synthesis is unavailable: {neural}"
            )
            assert neural["volume"] == 0.9 and neural["stopped"], f"Neural audio volume/stop failed: {neural}"

            sound = audio_pg.evaluate(
                """async () => {
                    const T = __T, ctx = new OfflineAudioContext(1, 44100 * 5, 44100);
                    const old = T.sfxSwap(ctx);
                    try {
                        T.sfxOoh();
                        T.sfxBoo(1);
                        T.sfxClap(.5);
                        T.sfxPost();
                        T.sfxWhistles(4, .8);
                        T.sfxChant(1, .8);
                        const rendered = await ctx.startRendering();
                        const data = rendered.getChannelData(0);
                        let peak = 0, power = 0;
                        for (const sample of data) {
                            peak = Math.max(peak, Math.abs(sample));
                            power += sample * sample;
                        }
                        return { peak, rms: Math.sqrt(power / data.length) };
                    } finally {
                        T.sfxBack(old);
                    }
                }"""
            )
            assert sound["rms"] > 0.001, f"Procedural crowd effects rendered silence: {sound}"
            assert sound["peak"] < 1, f"Procedural sound mix clips: {sound}"

            packed = audio_pg.evaluate(
                """async () => {
                    const T = __T, oldFetch = window.fetch, sampleCount = 4410;
                    const bytes = new ArrayBuffer(44 + sampleCount * 2), view = new DataView(bytes);
                    view.setUint32(0, 0x46464952, true); view.setUint32(4, 36 + sampleCount * 2, true);
                    view.setUint32(8, 0x45564157, true); view.setUint32(12, 0x20746d66, true);
                    view.setUint32(16, 16, true); view.setUint16(20, 1, true); view.setUint16(22, 1, true);
                    view.setUint32(24, 44100, true); view.setUint32(28, 88200, true);
                    view.setUint16(32, 2, true); view.setUint16(34, 16, true);
                    view.setUint32(36, 0x61746164, true); view.setUint32(40, sampleCount * 2, true);
                    for (let i = 0; i < sampleCount; i++) view.setInt16(44 + i * 2, Math.sin(i * 2 * Math.PI * 220 / 44100) * 4000, true);
                    let fetches = 0;
                    window.fetch = async () => { fetches++; return new Response(bytes, { headers: { 'Content-Type': 'audio/wav' } }); };
                    window.TB_AUDIO_PACK.sounds.test_loop = { file: 'test.wav', loop: true };
                    const ctx = new OfflineAudioContext(1, 44100, 44100), oldAudio = T.sfxSwap(ctx);
                    try {
                        const started = T.sfxAsset('test_loop', { loop: true, channel: 'test', volume: .5, fade: .1 });
                        await new Promise(resolve => setTimeout(resolve, 30));
                        T.sfxStopAsset('test', .1);
                        const rendered = await ctx.startRendering(), data = rendered.getChannelData(0);
                        let peak = 0;
                        for (const sample of data) peak = Math.max(peak, Math.abs(sample));
                        return { started, fetches, peak };
                    } finally {
                        T.sfxBack(oldAudio);
                        window.fetch = oldFetch;
                        delete window.TB_AUDIO_PACK.sounds.test_loop;
                    }
                }"""
            )
            assert packed["started"] and packed["fetches"] == 1, f"Generated sound asset did not load exactly once: {packed}"
            assert packed["peak"] > 0.001 and packed["peak"] < 1, f"Generated sound asset failed to play cleanly: {packed}"
            audio_pg.close()

            # Live tactics: change formation, pressing, width, and open individual instructions modal
            pre_tac = pg.evaluate("() => ({ f: __T.G.tac.f, pr: __T.G.tac.pr, wd: __T.G.tac.wd })")
            pg.select_option("#mFm", "4-3-3")
            pg.select_option("#mPr", "2")
            pg.select_option("#mWd", "2")
            pg.click('[data-a="mtacopen"]')
            pg.wait_for_timeout(150)
            mti_sel = pg.locator('[data-mti]').nth(2)
            mti_sel.select_option("atk")
            pg.click('[data-a="mtacx"]')
            pg.wait_for_timeout(150)

            # Batch substitution: queue 2 swaps in the same stoppage
            pg.click("#mSub")
            pg.wait_for_timeout(200)
            pg.click('[data-so]')
            pg.click('[data-si]')
            pg.click('[data-a="subadd"]')
            pg.wait_for_timeout(150)
            pg.click('[data-so]')
            pg.click('[data-si]')
            pg.click('[data-a="subok"]')
            pg.wait_for_timeout(200)

            sub_state = pg.evaluate("() => ({ pend: (__T.lvM().subPend || []).length, subs: __T.lvM().subs })")
            assert sub_state["pend"] == 2 or sub_state["subs"] == 3, f"Expected 2 queued/applied subs, got {sub_state}"

            # Wait a few ticks to observe live stamina drain before skipping
            pg.wait_for_timeout(1500)
            mid_fit = pg.evaluate(
                """() => {
                    const M = __T.lvM();
                    const ps = M.xi.map(id => __T.G.pl.find(p => p.id === id)).filter(p => p && p.pos !== 'GOL');
                    return { minFit: Math.min(...ps.map(p => p.fit)), subs: M.subs, info: document.querySelector('#mFitInfo').textContent };
                }"""
            )
            assert mid_fit["minFit"] < 100, f"Expected live stamina drop, got {mid_fit}"
            assert "Fôlego do time:" in mid_fit["info"], f"Expected #mFitInfo text, got {mid_fit['info']}"

            # Skip to end and inspect enriched post-match modal
            pg.click('[data-a="skip"]')
            pg.wait_for_timeout(250)
            modal_txt = pg.locator("#mdl").inner_text()
            assert "Tática:" in modal_txt and "Notas do nosso time" in modal_txt and "Notas do " in modal_txt, (
                f"Post-match modal missing enriched sections: {modal_txt[:300]}"
            )
            pg.click('[data-a="mdone"]')
            pg.wait_for_timeout(250)

            # Temporary match tactic must revert after mdone when #mKeepTac is unchecked
            post_tac = pg.evaluate("() => ({ f: __T.G.tac.f, pr: __T.G.tac.pr, wd: __T.G.tac.wd })")
            assert post_tac == pre_tac, f"Expected pre-match tactic {pre_tac}, got {post_tac}"

            # 2. Interactive squad scatter plot in Stats > Análise do time
            pg.click('[data-tab="stats"]')
            pg.click('[data-st="an"]')
            pg.wait_for_timeout(150)
            dot = pg.locator('svg circle[data-p]').first
            dot_id = dot.get_attribute("data-p")
            dot.dispatch_event("click")
            pg.wait_for_timeout(150)
            assert not pg.locator("#modal").evaluate("el => el.classList.contains('hide')"), "Expected playerModal to open from svgSquad dot"
            pg.click('[data-a="close"]')
            pg.wait_for_timeout(100)

            # 3. Mercado: watchlist + comparison in playerModal + pre-contract
            pg.click('[data-tab="mercado"]')
            pg.wait_for_timeout(150)
            pg.locator('[data-watch]').first.click()
            pg.wait_for_timeout(100)
            pg.select_option("#mfC", "watch")
            pg.wait_for_timeout(150)
            watch_rows = pg.locator("tbody tr").count()
            assert watch_rows >= 1, "Expected at least 1 watched player in filtered Mercado"

            # Open player modal from Mercado and verify comparison box + watch button
            pg.locator('tbody button[data-p]').first.click()
            pg.wait_for_timeout(150)
            pm_txt = pg.locator("#mdl").inner_text()
            assert "Comparação com seu melhor" in pm_txt and "Observado" in pm_txt, f"Missing comparison/watch in playerModal: {pm_txt[:250]}"
            pg.click('[data-a="close"]')
            pg.select_option("#mfC", "")

            if mode == "desktop":
                # Test #mKeepTac preserving formation & test pre-contract arrival at season end + full season roundtrip
                pre_res = pg.evaluate(
                    """async () => {
                        const T = __T;
                        // Advance into July so pre-contracts open
                        const startYear = T.G.year;
                        let guard = 0;
                        while (T.G.year === startYear && new Date(T.G.day * 86400000).getUTCMonth() + 1 < 7 && guard++ < 400) {
                            T.G.conf = 60;
                            if (T.curUF()) T.quickPlay();
                            else T.advance();
                        }
                        // Pick an eligible player with a contract ending this season
                        const cand = T.G.pl.find(p => p.club && p.club !== 'USR' && p.club !== 'RET' && !p.loanFrom && !p.loanOwner && p.ct <= T.G.year && p.ovr <= 68);
                        if (!cand) return { skippedPre: true };
                        cand.ovr = 30;
                        const pid = cand.id;
                        // Trigger pre-contract via UI/helper
                        T.G.tab = 'mercado';
                        T.render();
                        return { pid, name: cand.n, y0: T.G.year };
                    }"""
                )
                assert "pid" in pre_res, f"No pre-contract candidate found: {pre_res}"
                pg.evaluate("(pid) => { const T = __T; T.playerModal(pid); }", pre_res["pid"])
                pg.wait_for_timeout(150)
                pg.click('#mdl [data-s="pre"]')
                pg.wait_for_timeout(150)

                # Advance days until pre-contract inbox offer arrives and accept it
                pre_accepted = pg.evaluate(
                    """(pid) => {
                        const T = __T;
                        for (let i = 0; i < 30; i++) {
                            if (T.curUF()) T.quickPlay();
                            else T.advance();
                            const m = T.G.inbox.find(x => !x.done && x.act && x.act.k === 'pre' && x.act.pid === pid);
                            if (m) {
                                document.querySelector('#modal')?.classList.add('hide');
                                T.G.tab = 'caixa';
                                T.render();
                                return m.id;
                            }
                        }
                        return null;
                    }""",
                    pre_res["pid"],
                )
                assert pre_accepted, "Expected pre-contract offer in inbox"
                pg.click(f'[data-m="{pre_accepted}"][data-y="1"]')
                pg.wait_for_timeout(150)

                original_pre_salary = pg.evaluate(
                    "(pid) => __T.G.pre[pid].sal",
                    pre_res["pid"],
                )
                duplicate_id = pg.evaluate(
                    """({ pid, originalSalary }) => {
                        const T = __T;
                        const id = 'mtest-duplicate-pre';
                        T.G.inbox.unshift({
                            id,
                            d: T.G.day,
                            from: 'Teste',
                            title: 'Oferta duplicada de pré-contrato',
                            body: 'Oferta de regressão',
                            act: { k: 'pre', pid, sal: originalSalary + 100000 },
                            read: false,
                        });
                        T.G.tab = 'caixa';
                        T.render();
                        return id;
                    }""",
                    {"pid": pre_res["pid"], "originalSalary": original_pre_salary},
                )
                pg.click(f'[data-m="{duplicate_id}"][data-y="1"]')
                duplicate_pre = pg.evaluate(
                    """({ pid, id }) => ({
                        salary: __T.G.pre[pid].sal,
                        done: __T.G.inbox.find(m => m.id === id).done,
                    })""",
                    {"pid": pre_res["pid"], "id": duplicate_id},
                )
                assert duplicate_pre["salary"] == original_pre_salary, (
                    f"Duplicate offer changed the signed salary: {duplicate_pre}"
                )
                assert duplicate_pre["done"] == "Pré-contrato já assinado", (
                    f"Expected duplicate offer to be rejected: {duplicate_pre}"
                )

                # Test keepTac in live match
                pg.evaluate(
                    """() => {
                        const T = __T;
                        let k = 0;
                        while (!T.curUF() && k++ < 100) T.advance();
                        document.querySelector('#modal')?.classList.add('hide');
                        T.startMatch(T.curUF());
                    }"""
                )
                pg.wait_for_timeout(300)
                pg.select_option("#mFm", "3-5-2")
                pg.check("#mKeepTac")
                pg.click('[data-a="skip"]')
                pg.wait_for_timeout(200)
                pg.click('[data-a="mdone"]')
                pg.wait_for_timeout(200)
                kept_f = pg.evaluate("() => __T.G.tac.f")
                assert kept_f == "3-5-2", f"Expected kept formation 3-5-2, got {kept_f}"

                # Finish season and confirm pre-contract player joined USR + export/import roundtrip
                res = pg.evaluate(
                    """async (pid) => {
                        const T = __T;
                        const y0 = T.G.year;
                        let n = 0;
                        while (T.G.year === y0 && n++ < 3000) {
                            T.G.conf = 60;
                            if (T.curUF()) T.quickPlay();
                            else T.advance();
                        }
                        const closeBtn = document.querySelector('[data-a="close"]');
                        if (closeBtn) closeBtn.click();
                        const p = T.G.pl.find(x => x.id === pid);
                        const code = await T.exportCode();
                        const y1 = T.G.year, plLen = T.G.pl.length;
                        await T.importCode(code);
                        return {
                            y0,
                            y1,
                            preClub: p ? p.club : null,
                            same: T.G.year === y1 && T.G.pl.length === plLen,
                            kb: Math.round(code.length / 1024),
                            v: T.G.v,
                        };
                    }""",
                    pre_res["pid"],
                )
                print(f"[{mode}] v5.0 full check:", res)
                assert res["y1"] == res["y0"] + 1, f"Expected year advance, got {res}"
                assert res["preClub"] == "USR", f"Expected pre-contract player to join USR, got {res['preClub']}"
                assert res["same"], "Export/import roundtrip mismatch"
                assert res["v"] == 49, f"Expected G.v == 49, got {res['v']}"

                # A pending compressed save must be flushed before reload closes the page
                pg.wait_for_timeout(500)
                expected_cash = 987654321
                pg.evaluate("(cash) => { __T.G.cash = cash; __T.save(); }", expected_cash)
                pg.reload()
                local_save = pg.evaluate(
                    """async () => {
                        const loaded = await __T.load();
                        return { loaded, cash: __T.G && __T.G.cash };
                    }"""
                )
                assert local_save["loaded"], "Expected the local save to load after reload"
                assert local_save["cash"] == expected_cash, f"Immediate reload lost the latest save: {local_save}"

                cloud_restore = pg.evaluate(
                    """async () => {
                        const T = __T, key = 'tecnico-brasil-v1';
                        const oldSave = localStorage.getItem(key);
                        localStorage.setItem('tb-cs-1', JSON.stringify({ rev: 1, dirty: false }));
                        const meta = { n: 'Cloud save', d: '14/12/2026' };
                        T.CS.on = true;
                        T.CS.ad = {
                            head: async () => ({ rev: 2, meta, lb: 'outro aparelho' }),
                            lockOf: async () => null,
                            get: async () => ({ h: { rev: 2, meta }, s: 'remote save' }),
                            put: async () => ({ rev: 1 }),
                        };
                        const setItem = Storage.prototype.setItem;
                        try {
                            Storage.prototype.setItem = function (name, value) {
                                if (name === key) throw new DOMException('quota', 'QuotaExceededError');
                                return setItem.call(this, name, value);
                            };
                            const proceed = await T.csBeforeLoad(1);
                            return { proceed, preserved: localStorage.getItem(key) === oldSave };
                        } finally {
                            Storage.prototype.setItem = setItem;
                        }
                    }"""
                )
                assert cloud_restore["proceed"] is False, f"Failed cloud restore must block stale load: {cloud_restore}"
                assert cloud_restore["preserved"], f"Failed cloud restore must preserve the local save: {cloud_restore}"

            ctx.close()
        browser.close()

    if errors:
        print("ERRORS:")
        for e in errors:
            print(" -", e)
        sys.exit(1)
    print("ALL V5.0 CHECKS PASSED")


if __name__ == "__main__":
    run_suite()
