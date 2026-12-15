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

            personality = pg.evaluate(
                """() => {
                    const T = __T, players = T.G.pl.filter(p => p.club === "USR" && !p.inj && !p.sus);
                    const p = players[0], a = players[1], first = T.persOf(p).pt;
                    const traits = T.traitsOf("referee-fixture", "referee");
                    const ref = T.refOf("referee-fixture"), assistant = T.assistantOf("referee-fixture", 1);
                    T.evMail("conflict", { pid: p.id, other: a.id, mediator: players[2].id });
                    const event = T.G.inbox.find(m => m.act && m.act.id === "conflict");
                    T.evAct(event, true);
                    T.G.refs.legacy = { h: .1, q: .6, j: 1, pol: 8, cd: 0 };
                    T.G.brb = { u: 0 };
                    T.G.brbI = { d: T.G.day + 5, p: .4 };
                    T.G.v = 55;
                    migrate();
                    return {
                        stable: JSON.stringify(first) === JSON.stringify(T.persOf(p).pt),
                        playerValuesValid: Object.values(first).every(v => Number.isInteger(v) && v >= 5 && v <= 99),
                        refereeHasOnlyProfessionalTraits: !("integrity" in traits) && ref.h === undefined && !("integrity" in assistant.pt),
                        roles: ["coach", "president", "director"].every(role =>
                            Object.values(T.traitsOf("fixture", role)).every(v => Number.isInteger(v) && v >= 20 && v <= 90)
                        ),
                        conflictResolved: !!event.done,
                        migrationSafe: T.G.v === 58 && !!T.G.story && !!T.G.rel && !!T.G.identityByClub && T.G.refs.legacy.h === undefined && T.G.refs.legacy.pol === 0 && !T.G.brb && !T.G.brbI,
                    };
                }"""
            )
            assert personality["stable"], f"Player personality changed between reads: {personality}"
            assert personality["playerValuesValid"], f"Player traits are outside the 0–100 scale: {personality}"
            assert personality["refereeHasOnlyProfessionalTraits"], f"Referee traits should be professional, not ethical judgments: {personality}"
            assert personality["roles"], f"Staff traits are missing or out of range: {personality}"
            assert personality["conflictResolved"], f"Personality-driven locker-room event did not resolve: {personality}"
            assert personality["migrationSafe"], f"Legacy save migration retained obsolete referee data: {personality}"

            dialogues = pg.evaluate(
                """() => {
                    const T = __T, p = T.G.pl.find(p => p.club === "USR" && !p.inj && !p.sus);
                    const oldMor = p.mor, oldDay = T.G.day, oldProm = T.G.prm, oldMem = T.dlgD().p[p.id];
                    const oldRelations = JSON.parse(JSON.stringify(T.G.rel || {}));
                    p.mor = 30;
                    T.playerModal(p.id);
                    document.querySelector(`[data-talkp="${p.id}"]`).click();
                    const first = document.querySelector("#mdl").textContent;
                    const optionCount = document.querySelectorAll("#mdl [data-tk]").length;
                    document.querySelector('#mdl [data-tk="1"]').click();
                    const saved = T.dlgD().p[p.id];
                    T.playerModal(p.id);
                    document.querySelector(`[data-talkp="${p.id}"]`).click();
                    const cooldown = !document.querySelector("#mdl").textContent.includes("Conversa com");
                    T.G.day = oldDay + 14;
                    T.playerModal(p.id);
                    document.querySelector(`[data-talkp="${p.id}"]`).click();
                    const followUp = document.querySelector("#mdl").textContent;
                    T.talkAns(2);
                    const relationshipAdvanced = !!T.G.rel[p.id] && T.G.rel[p.id].n > ((oldRelations[p.id] || {}).n || 0);
                    p.mor = oldMor; T.G.day = oldDay; T.G.prm = oldProm;
                    if (oldMem) T.dlgD().p[p.id] = oldMem; else delete T.dlgD().p[p.id];
                    T.render();
                    T.G.meet = null; T.dlgD().meet = null;
                    T.meetModal();
                    const meeting = document.querySelector("#mdl").textContent;
                    T.meetAns(1);
                    const meetingMemory = T.dlgD().meet;
                    T.G.rel = oldRelations;
                    return {
                        personalized: first.includes("essa fase está pesando"),
                        options: optionCount,
                        recorded: saved && saved.choice === 1,
                        relationshipAdvanced,
                        cooldown,
                        remembers: followUp.includes("Na última conversa, você explicou meu papel"),
                        meetingContext: meeting.includes("Reunião com o elenco") && meeting.includes("moral média"),
                        meetingMemory: meetingMemory && meetingMemory.choice === 1,
                    };
                }"""
            )
            assert dialogues["personalized"], f"Player dialogue did not reflect low morale: {dialogues}"
            assert dialogues["options"] == 4, f"Player dialogue choices were missing: {dialogues}"
            assert dialogues["recorded"] and dialogues["remembers"], f"Player conversation history was not continued: {dialogues}"
            assert dialogues["relationshipAdvanced"], f"Player conversation did not update persistent trust/respect: {dialogues}"
            assert dialogues["cooldown"], f"Direct player conversation cooldown was not enforced: {dialogues}"
            assert dialogues["meetingContext"] and dialogues["meetingMemory"], f"Team meeting dialogue was not contextual or remembered: {dialogues}"

            supporters = pg.evaluate(
                """() => {
                    const T = __T, o = T.socD(), cash0 = T.G.cash;
                    const start = o.n, rev = T.socRev();
                    const ythNet = T.ythD().net;
                    T.socPlan(0);
                    const popularTarget = T.socTgt();
                    o.cd = 0; T.socPlan(2);
                    const premiumTarget = T.socTgt();
                    o.cd = 0; T.socPlan(1);
                    T.socCamp(0);
                    const campaign = !!o.cp, paid = T.G.cash < cash0;
                    o.mk = 0; o.n = 5000; T.socMonthly();
                    const milestone = T.G.inbox.some(m => /Marca histórica de sócios/.test(m.t || m.title || ""));
                    const card = T.socCard();
                    return { start, rev, popularTarget, premiumTarget, campaign, paid, milestone, ythNet,
                             cardOk: card.includes("Sócio-torcedor") && !/NaN|undefined/.test(card) };
                }"""
            )
            assert supporters["start"] > 0 and supporters["rev"] > 0, f"Supporter program did not start: {supporters}"
            assert supporters["popularTarget"] > supporters["premiumTarget"], f"Cheaper plan should attract more members: {supporters}"
            assert supporters["campaign"] and supporters["paid"], f"Supporter campaign was not charged/started: {supporters}"
            assert supporters["milestone"], f"Supporter milestone news missing: {supporters}"
            assert supporters["cardOk"], f"Supporter card rendering is broken: {supporters}"
            assert supporters["ythNet"] == supporters["ythNet"] and supporters["ythNet"] >= 0, f"Youth network value is invalid: {supporters}"

            derby_party = pg.evaluate(
                """() => {
                    const T = __T, G = T.G, o = T.socD(), riv = T.rivalsOf("USR");
                    if (!riv.length) throw new Error("Founded club has no rivals for the derby party test");
                    const other = Object.keys(G.clubs).find(k => k !== "USR" && !riv.includes(k) && !G.clubs[k].co);
                    const home = { h: "USR", a: riv[0], lab: "Gauchão · teste" }, away = { h: riv[0], a: "USR", lab: "Gauchão · teste" };
                    const old = { n: o.n, fx: o.fx, cash: G.cash, fan: G.fan };
                    o.n = 3000; o.fx = 0;
                    const plain = T.festaOf(home);
                    T.socFesta();
                    const backed = T.festaOf(home), visit = T.festaOf(away), none = T.festaOf({ h: "USR", a: other, lab: "Teste" });
                    const pub = T.festaPub(home, 100000, 20000), att = T.festaAtt(home, 2000);
                    const cash0 = G.cash, inbox0 = G.inbox.length;
                    T.festaAfter(home, { gh: 1, ga: 0, att: 3900 });
                    const charged = cash0 - G.cash, news = G.inbox.slice(0, G.inbox.length - inbox0).some(m => /Festa da torcida/.test(m.title || ""));
                    const card = T.socCard();
                    T.socFesta();
                    const off = !T.socD().fx;
                    Object.assign(o, { n: old.n, fx: old.fx }); G.cash = old.cash; G.fan = old.fan;
                    return { plainLv: plain && plain.lv, backedLv: backed && backed.lv, soc: backed && backed.soc, car: visit && visit.car,
                             visitHome: visit && visit.hu, none, pub, att, charged, news, off,
                             cardOk: card.includes('data-socf') && !/NaN|undefined/.test(card) };
                }"""
            )
            assert derby_party["none"] is None, f"Non-derby should not get a derby party: {derby_party}"
            assert 1 <= derby_party["plainLv"] <= derby_party["backedLv"] <= 3, f"Club backing should raise the party level: {derby_party}"
            assert derby_party["soc"] > 0 and derby_party["car"] > 0 and not derby_party["visitHome"], f"Members should fill the stands and travel: {derby_party}"
            assert derby_party["pub"] > 20000 and derby_party["att"] > 2000, f"Derby crowd should grow with the party: {derby_party}"
            assert derby_party["charged"] > 0 and derby_party["news"], f"Backed derby party was not charged/reported: {derby_party}"
            assert derby_party["cardOk"] and derby_party["off"], f"Derby party toggle is broken: {derby_party}"

            stories = pg.evaluate(
                """() => {
                    const T = __T, p = T.G.pl.find(p => p.club === "USR" && !p.inj && !p.sus);
                    const old = {
                        story: JSON.parse(JSON.stringify(T.G.story)), inbox: T.G.inbox.slice(), nid: T.G.nid,
                        day: T.G.day, tab: T.G.tab, j: p.j, mor: p.mor, prm: T.G.prm,
                        rel: T.G.rel[p.id] && JSON.parse(JSON.stringify(T.G.rel[p.id])),
                        tl: JSON.parse(JSON.stringify(T.G.tl || [])), fan: T.G.fan,
                    };
                    const started = T.storyStart("prospect", p.id), active = T.G.story.active;
                    T.G.tab = "caixa"; T.render();
                    const choices = document.querySelectorAll(`[data-story="${active.id}"]`).length;
                    document.querySelector(`[data-story="${active.id}"][data-choice="0"]`).click();
                    const choiceSaved = T.G.story.active.stage === 1;
                    p.j = old.j + 2; T.G.story.active.due = T.G.day; T.storyTick();
                    const resolved = !T.G.story.active && T.G.story.log.length === 1;
                    T.G.tab = "memoria"; T.render();
                    const memoryVisible = document.body.textContent.includes("Histórias da carreira") &&
                        document.body.textContent.includes("ganhou espaço");
                    T.G.story = old.story; T.G.inbox = old.inbox; T.G.nid = old.nid;
                    T.G.day = old.day; T.G.tab = old.tab; p.j = old.j; p.mor = old.mor; T.G.prm = old.prm;
                    T.G.fan = old.fan; T.G.tl = old.tl;
                    if (old.rel) T.G.rel[p.id] = old.rel; else delete T.G.rel[p.id];
                    const cancelState = {
                        story: JSON.parse(JSON.stringify(T.G.story)), inbox: T.G.inbox.slice(),
                        nid: T.G.nid, tl: JSON.parse(JSON.stringify(T.G.tl || []))
                    };
                    const cancelStarted = T.storyStart("group"), cancelId = T.G.story.active && T.G.story.active.id;
                    T.storyCancel();
                    const cancelResolved = cancelStarted && !T.G.story.active &&
                        T.G.inbox.find(m => m.act && m.act.sid === cancelId).done === "Encerrada com a mudança de clube";
                    T.G.story = cancelState.story; T.G.inbox = cancelState.inbox;
                    T.G.nid = cancelState.nid; T.G.tl = cancelState.tl;
                    T.render(); T.save();
                    return { started, choices, choiceSaved, resolved, memoryVisible, cancelResolved };
                }"""
            )
            assert stories["started"] and stories["choices"] == 3, f"Career story did not open with meaningful choices: {stories}"
            assert stories["choiceSaved"] and stories["resolved"], f"Career story did not retain and resolve its chapter: {stories}"
            assert stories["memoryVisible"], f"Resolved story was missing from Career Memory: {stories}"
            assert stories["cancelResolved"], f"Club change did not close the active career story: {stories}"

            development = pg.evaluate(
                """() => {
                    const T = __T, youth = T.G.yth.sq[0], mentor = T.G.pl.filter(p => p.club === "USR" && p.age >= 24 && !p.inj).sort((a, b) => T.persOf(b).ld - T.persOf(a).ld)[0];
                    if (!youth || !mentor) return { assigned: false, challengeChoices: false };
                    const oldMentors = { ...T.G.yth.mentors }, oldRelation = T.G.rel[mentor.id] && { ...T.G.rel[mentor.id] };
                    const oldTimeline = JSON.parse(JSON.stringify(T.G.tl)), oldTab = T.G.tab;
                    T.G.tab = "base"; T.render();
                    document.querySelector(`[data-ymopen="${youth.id}"]`).click();
                    const mentorVisible = !!document.querySelector(`#ymPick option[value="${mentor.id}"]`);
                    document.querySelector("#ymPick").value = mentor.id;
                    document.querySelector(`[data-yment="${youth.id}"]`).click();
                    const assigned = mentorVisible && T.G.yth.mentors[youth.id] === mentor.id;
                    const challengeChoices = ["academia", "torcida"].every(k => !!T.CHL[k]);
                    T.G.yth.mentors = oldMentors; T.G.tl = oldTimeline;
                    if (oldRelation) T.G.rel[mentor.id] = oldRelation; else delete T.G.rel[mentor.id];
                    const candidate = T.G.pl.find(p => p.club && p.club !== "USR" && !p.loanOwner);
                    const oldChallenge = T.G.chal, oldInbox = T.G.inbox.slice(), oldQueue = T.G.q.slice();
                    const oldNid = T.G.nid, oldChallengeTimeline = JSON.parse(JSON.stringify(T.G.tl));
                    T.chalStart("nob");
                    const queueLength = T.G.q.length;
                    T.suggest("loanin", candidate.id);
                    const requestBlocked = T.G.q.length === queueLength;
                    const originalClub = candidate.club;
                    T.resolveQ({ t: "loanin", pid: candidate.id });
                    const pendingBlocked = candidate.club === originalClub &&
                        T.G.inbox[0].title === "Desafio: contratação bloqueada";
                    T.G.chal = oldChallenge; T.G.inbox = oldInbox; T.G.q = oldQueue;
                    T.G.nid = oldNid; T.G.tl = oldChallengeTimeline;
                    T.G.tab = oldTab; T.render(); T.save();
                    return { assigned, challengeChoices, requestBlocked, pendingBlocked };
                }"""
            )
            assert (
                development["assigned"] and development["challengeChoices"]
                and development["requestBlocked"] and development["pendingBlocked"]
            ), f"Mentorship or replayable career modes failed: {development}"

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

            career_systems = pg.evaluate(
                """() => {
                    const T = __T, M = T.lvM();
                    const oldMatch = { gu: M.gu, go: M.go, opPlan: M.opPlan, opFactor: M.opFactor, adaptText: M.adaptText };
                    M.opPlan = null; M.gu = 0; M.go = 1;
                    const trailing = T.oppAdaptAtHT(), trailingPlan = M.opPlan;
                    M.opPlan = null; M.gu = 1; M.go = 0;
                    const leading = T.oppAdaptAtHT(), leadingPlan = M.opPlan;
                    Object.assign(M, oldMatch);

                    const oldIdentity = JSON.parse(JSON.stringify(T.G.identity || null));
                    const oldIdentityByClub = JSON.parse(JSON.stringify(T.G.identityByClub || {}));
                    const oldFan = T.G.fan, oldStyle = T.G.tac.st;
                    T.G.identity = { games: 0, attack: 0, academy: 0, grit: 0, community: 0 };
                    T.G.identityByClub = {}; T.G.tac.st = 2;
                    for (let i = 0; i < 5; i++) {
                        const home = i === 4, us = home ? 0 : 1, opp = 1 - us;
                        const events = i === 0
                            ? [{ s: opp, t: "g", m: 10 }, { s: us, t: "g", m: 25 }, { s: us, t: "g", m: 55 }]
                            : [{ s: us, t: "g", m: 10 }, { s: us, t: "g", m: 25 }, { s: opp, t: "g", m: 55 }];
                        T.identityAfter({
                            h: home ? "USR" : M.opp, a: home ? M.opp : "USR",
                            res: { gh: home ? 2 : 1, ga: home ? 1 : 2, xi: [], d: { ap: [[], []], ev: events } }
                        }, "V");
                    }
                    const culture = {
                        label: T.clubIdentity(), bonus: T.cultureBonus(),
                        counters: { ...T.G.identity }, supportedByHomeWins: T.G.fan > oldFan
                    };
                    T.G.identity = oldIdentity; T.G.identityByClub = oldIdentityByClub;
                    T.G.fan = oldFan; T.G.tac.st = oldStyle;
                    return {
                        trailingPlan, leadingPlan, trailing, leading,
                        culture
                    };
                }"""
            )
            assert career_systems["trailingPlan"] == "attack" and career_systems["leadingPlan"] == "compact", (
                f"Opponent halftime adaptation did not react to the score: {career_systems}"
            )
            assert "atrás" in career_systems["trailing"] and "protege" in career_systems["leading"], (
                f"Opponent tactical changes were not communicated to the player: {career_systems}"
            )
            assert (
                career_systems["culture"]["label"] == "Jogo ofensivo"
                and career_systems["culture"]["counters"]["grit"] > 0
                and career_systems["culture"]["bonus"] > 0
                and career_systems["culture"]["supportedByHomeWins"]
            ), f"Club identity did not reflect match results and influence support: {career_systems}"

            movement = pg.evaluate(
                """() => {
                    const p = { x: 0, y: 0 };
                    const first = mMovePlayer(p, { x: 10, y: 0 }, 10, .02);
                    const second = mMovePlayer(p, { x: 10, y: 0 }, 10, .02);
                    const beforeTurn = p.x;
                    mMovePlayer(p, { x: -10, y: 0 }, 10, .02);
                    const carriesMomentum = p.x > beforeTurn;
                    let maxSpeed = Math.max(first, second);
                    for (let i = 0; i < 120; i++) maxSpeed = Math.max(maxSpeed, mMovePlayer(p, { x: -10, y: 0 }, 10, .02));
                    return { first, second, carriesMomentum, maxSpeed, remaining: Math.abs(p.x + 10) };
                }"""
            )
            assert movement["second"] > movement["first"], f"Expected player acceleration, got {movement}"
            assert movement["carriesMomentum"], f"Expected smooth direction change with inertia, got {movement}"
            assert movement["maxSpeed"] <= 10.001, f"Player exceeded maximum movement speed: {movement}"
            assert movement["remaining"] < 0.05, f"Player did not settle at the movement target: {movement}"

            weather = pg.evaluate(
                """() => {
                    const south = lvWeatherProfile("RS", "BRA", 7);
                    const northeast = lvWeatherProfile("CE", "BRA", 7);
                    const wetAmazon = lvWeatherProfile("AM", "BRA", 2);
                    const dryAmazon = lvWeatherProfile("AM", "BRA", 8);
                    const a = lvWeatherFor({ uf: "RS" }, 7, "D", "same-fixture");
                    const b = lvWeatherFor({ uf: "RS" }, 7, "D", "same-fixture");
                    const stormStop = Array.from({ length: 2000 }, (_, i) => lvWeatherFor({ uf: "AM" }, 2, "D", `storm-${i}`))
                        .find(w => w.eventType === "storm" || w.eventType === "flood");
                    const lightFailure = Array.from({ length: 2000 }, (_, i) => lvWeatherFor({ uf: "RS" }, 7, "D", `light-${i}`))
                        .find(w => w.eventType === "blackout");
                    const M = __T.lvM(), player = __T.G.pl.find(p => p.id === M.xi.find(Boolean));
                    const clear = { t: 20, humidity: .5, wet: 0, rough: .25, wind: 5, snow: false };
                    const harsh = { t: 34, humidity: .9, wet: 1, rough: 3, wind: 75, snow: false };
                    return {
                        south, northeast, wetAmazon, dryAmazon,
                        stable: JSON.stringify(a) === JSON.stringify(b),
                        stormStop, lightFailure,
                        live: { region: M.wx.region, temperature: M.wx.t, text: M.wx.txt },
                        ratings: [lvWeatherRating(M.xi, clear), lvWeatherRating(M.xi, harsh)],
                        loads: [lvWeatherLoad(player, clear), lvWeatherLoad(player, harsh)],
                    };
                }"""
            )
            assert weather["south"]["min"] < weather["northeast"]["min"], f"Southern winter should be colder than the Northeast: {weather}"
            assert weather["south"]["snowChance"] > 0 and weather["northeast"]["snowChance"] == 0, (
                f"Snow should be possible in the South, not in the Northeast: {weather}"
            )
            assert weather["wetAmazon"]["rainChance"] > weather["dryAmazon"]["rainChance"], (
                f"Amazon wet/dry seasons were not reflected: {weather}"
            )
            assert weather["stable"], f"Weather should be stable for the same fixture and date: {weather}"
            assert weather["live"]["region"] and weather["live"]["temperature"] is not None, (
                f"Live match should expose its generated conditions: {weather}"
            )
            for event in (weather["stormStop"], weather["lightFailure"]):
                assert event and (18 <= event["eventMin"] <= 42 or 54 <= event["eventMin"] <= 80), (
                    f"Weather stoppages should be possible outside halftime: {event}"
                )
            assert weather["ratings"][1] < weather["ratings"][0], f"Harsh weather should reduce team rating: {weather}"
            assert weather["loads"][1] > weather["loads"][0], f"Harsh weather should increase fatigue: {weather}"

            match_scenes = pg.evaluate(
                """() => {
                    const T = __T, oldPlan = T.G.tac.sp, plans = [];
                    try {
                        for (const plan of [0, 1, 2]) {
                            T.G.tac.sp = plan;
                            const beats = lvCornerScene("u", "fora");
                            plans.push({ text: beats.map(b => b.txt || "").join(" "), count: beats.length });
                        }
                    } finally {
                        T.G.tac.sp = oldPlan;
                    }
                    const f = { h: "USR", a: T.lvM().opp, lab: "Final" };
                    const final = T.postMatchScene(f, true, 2, 1, null);
                    const firstLeg = T.postMatchScene({ ...f, lab: "Final (ida)" }, true, 2, 1, null);
                    const returnLeg = T.postMatchScene({
                        ...f, lab: "Semifinal", first: { h: "USR", gh: 2, ga: 0 }
                    }, true, 0, 1, [4, 3]);
                    openModal(final.html, true);
                    const rendered = {
                        wide: document.querySelector("#mdl").classList.contains("wide"),
                        overflow: document.documentElement.scrollWidth > window.innerWidth,
                    };
                    closeModal();
                    return { plans, final, firstLeg, returnLeg, rendered };
                }"""
            )
            assert "cobra curto" in match_scenes["plans"][0]["text"], (
                f"Short-corner tactic should include a short pass: {match_scenes['plans'][0]}"
            )
            assert "primeiro pau" in match_scenes["plans"][1]["text"], (
                f"First-post tactic should target the near post: {match_scenes['plans'][1]}"
            )
            assert "segundo pau" in match_scenes["plans"][2]["text"], (
                f"Second-post tactic should target the far post: {match_scenes['plans'][2]}"
            )
            assert match_scenes["plans"][0]["count"] > match_scenes["plans"][1]["count"], (
                f"Short-corner routine should add an extra passing beat: {match_scenes['plans']}"
            )
            assert match_scenes["final"]["champion"] and "volta olímpica" in match_scenes["final"]["html"], (
                f"Final winner should receive the trophy ceremony: {match_scenes['final']}"
            )
            assert not match_scenes["firstLeg"]["decisive"], (
                f"First leg should not prematurely show a title ceremony: {match_scenes['firstLeg']}"
            )
            assert match_scenes["returnLeg"]["decisive"] and "agregado" in match_scenes["returnLeg"]["html"], (
                f"Deciding return leg should show aggregate context: {match_scenes['returnLeg']}"
            )
            assert match_scenes["rendered"]["wide"], f"Decision scene should use the wide modal: {match_scenes['rendered']}"
            assert not match_scenes["rendered"]["overflow"], (
                f"Decision scene causes horizontal overflow in {mode}: {match_scenes['rendered']}"
            )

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

            replay_state = pg.evaluate(
                """() => {
                    const M = __T.lvM(), old = {
                        q: M.q, hold: M.hold, rep: M.rep, angle: M.replayAngle,
                        paused: M.paused, spd: M.spd,
                    };
                    M.paused = true; M.q = []; M.hold = 0; M.rep = false; M.spd = 1;
                    lvReplay([
                        { x: 45, y: 40, d: .8, poses: [{ k: "u1", type: "shot" }] },
                        { x: 70, y: 50, d: .4 },
                    ], null);
                    const angles = [], poses = [];
                    for (let i = 0; i < 100 && M.q.length; i++) {
                        mBeat([], .1);
                        if (M.rep && angles[angles.length - 1] !== M.replayAngle) angles.push(M.replayAngle);
                        if (M.poses) poses.push(...M.poses.map(p => p.type));
                    }
                    const result = {
                        angles,
                        poses,
                        beats: M.q.length,
                        ended: !M.rep,
                    };
                    M.q = old.q; M.hold = old.hold; M.rep = old.rep; M.replayAngle = old.angle;
                    M.spd = old.spd; M.paused = old.paused;
                    if (!old.paused) sched();
                    return result;
                }"""
            )
            assert replay_state["angles"] == [0, 1], f"Replay should show both camera angles: {replay_state}"
            assert replay_state["beats"] == 0 and replay_state["ended"], (
                f"Replay should finish and clear its active state: {replay_state}"
            )
            assert "shot" in replay_state["poses"], f"Replay should preserve the shot action pose: {replay_state}"

            tactical_state = pg.evaluate(
                """() => {
                    const T = __T, M = T.lvM(), tac = T.G.tac;
                    const old = {
                        ln: tac.ln, wd: tac.wd, pr: tac.pr, ins: { ...tac.ins },
                        pos: M.pos, ball: { ...M.ball },
                    };
                    const index = 2, id = M.xi[index];
                    M.pos = "u"; M.ball.x = 60; M.ball.y = 50;
                    tac.ln = 0; tac.wd = 0; tac.ins = {};
                    const narrow = liveTargets(60, 50, 0)["u" + index];
                    tac.wd = 2;
                    const wide = liveTargets(60, 50, 0)["u" + index];
                    tac.ln = 2;
                    const highLine = liveTargets(60, 50, 0)["u" + index];
                    tac.ln = 0; tac.wd = 1; tac.ins[id] = "atk";
                    const attacking = liveTargets(60, 50, 0)["u" + index];
                    tac.ins[id] = "def";
                    const holding = liveTargets(60, 50, 0)["u" + index];
                    tac.ins[id] = "";
                    const defaultMark = liveTargets(60, 50, 0)["u" + index];
                    tac.ins[id] = "mark";
                    const marking = liveTargets(60, 50, 0)["u" + index];
                    const rival = M.oxi.map((pid, i) => ({ p: T.G.pl.find(p => p.id === pid), q: M.pp["o" + i] }))
                        .filter(x => x.p && x.q).sort((a, b) => b.p.ovr - a.p.ovr)[0].q;
                    const distance = p => Math.hypot(p.x - rival.x, p.y - rival.y);
                    const out = {
                        narrowSpan: Math.abs(narrow.y - 50),
                        wideSpan: Math.abs(wide.y - 50),
                        lineAdvance: highLine.x - narrow.x,
                        instructionAdvance: attacking.x - holding.x,
                        markingDistance: distance(marking),
                        defaultDistance: distance(defaultMark),
                    };
                    tac.ln = old.ln; tac.wd = old.wd; tac.pr = old.pr; tac.ins = old.ins;
                    M.pos = old.pos; M.ball = old.ball;
                    return out;
                }"""
            )
            assert tactical_state["wideSpan"] > tactical_state["narrowSpan"], (
                f"Width should spread the live formation: {tactical_state}"
            )
            assert tactical_state["lineAdvance"] > 0, f"High defensive line should advance players: {tactical_state}"
            assert tactical_state["instructionAdvance"] >= 7, f"Individual instructions should alter positioning: {tactical_state}"
            assert tactical_state["markingDistance"] < tactical_state["defaultDistance"], (
                f"Marking instruction should move its player toward the opponent star: {tactical_state}"
            )

            atmosphere = pg.evaluate(
                """() => {
                    const M = __T.lvM(), old = {
                        home: M.home, gu: M.gu, go: M.go, min: M.min, pos: M.pos, lab: M.f.lab,
                    };
                    M.home = true; M.f.lab = "Final"; M.gu = 0; M.go = 0; M.min = 20; M.pos = "o";
                    const level = crowdMood();
                    M.gu = 0; M.go = 1; M.min = 90;
                    const trailingLate = crowdMood();
                    M.pos = "u";
                    const homePossession = crowdMood();
                    Object.assign(M, old);
                    return { level, trailingLate, homePossession };
                }"""
            )
            assert atmosphere["trailingLate"]["home"] > atmosphere["level"]["home"], (
                f"Home crowd should become more animated when trailing late in a final: {atmosphere}"
            )
            assert atmosphere["homePossession"]["home"] > atmosphere["trailingLate"]["home"], (
                f"Home possession should raise the home crowd's energy: {atmosphere}"
            )

            stories = pg.evaluate(
                """() => {
                    const T = __T, M = T.lvM(), p = T.G.pl.find(x => x.id === M.xi.find(Boolean));
                    memD();
                    const old = {
                        age: p.age, stats: p.s, tl: T.G.tl.length, gst: T.G.gst, rival: T.G.rivGoals, tx: T.G.tx,
                    };
                    p.age = 19; p.s = {}; T.G.gst = {}; T.G.rivGoals = {};
                    T.G.tx = [{ pid: p.id, from: M.opp, to: "USR" }];
                    const match = goals => ({
                        res: { d: { ap: [[p.id], []], ev: Array.from({ length: goals }, () => ({ s: 0, t: "g", p: p.id })) } }
                    });
                    matchStories(match(3), 0, M.opp);
                    matchStories(match(1), 0, M.opp);
                    matchStories(match(1), 0, M.opp);
                    const text = T.G.tl.slice(old.tl).map(x => x.t).join(" | ");
                    p.age = old.age; p.s = old.stats; T.G.tl.length = old.tl;
                    T.G.gst = old.gst; T.G.rivGoals = old.rival; T.G.tx = old.tx;
                    return text;
                }"""
            )
            for story in ("estreia", "primeiro gol", "hat-trick", "ex-clube", "3 partidas seguidas"):
                assert story in stories, f"Expected career timeline story '{story}', got: {stories}"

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
                    const opp = M.oxi.map(id => M.oFit0[id] - M.oFit[id]).filter(Number.isFinite);
                    return { minFit: Math.min(...ps.map(p => p.fit)), oppDrop: Math.max(...opp), subs: M.subs, info: document.querySelector('#mFitInfo').textContent };
                }"""
            )
            assert mid_fit["minFit"] < 100, f"Expected live stamina drop, got {mid_fit}"
            assert mid_fit["oppDrop"] > 0, f"Expected opponent live stamina drop, got {mid_fit}"
            assert "Fôlego do time:" in mid_fit["info"], f"Expected #mFitInfo text, got {mid_fit['info']}"

            opponent_effect = pg.evaluate(
                """() => {
                    const M = __T.lvM();
                    const id = M.oxi.find(id => __T.G.pl.find(p => p.id === id && p.pos !== 'GOL'));
                    const original = M.oFit[id], before = M.lo;
                    M.oFit[id] = Math.max(25, original - 20);
                    calcL();
                    const after = M.lo;
                    M.oFit[id] = original;
                    calcL();
                    return { before, after };
                }"""
            )
            assert opponent_effect["after"] < opponent_effect["before"], (
                f"Expected opponent fatigue to reduce its scoring strength, got {opponent_effect}"
            )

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
                print(f"[{mode}] v5.9 full check:", res)
                assert res["y1"] == res["y0"] + 1, f"Expected year advance, got {res}"
                assert res["preClub"] == "USR", f"Expected pre-contract player to join USR, got {res['preClub']}"
                assert res["same"], "Export/import roundtrip mismatch"
                assert res["v"] == 58, f"Expected G.v == 58, got {res['v']}"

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
                            unlock: async () => {},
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

                press_ctx = browser.new_context(viewport=vp, has_touch=(mode == "mobile"))
                press_pg = press_ctx.new_page()
                press_pg.on(
                    "pageerror",
                    lambda e, current_mode=mode: errors.append(f"{current_mode} press pageerror: {e}"),
                )
                press_pg.goto(INDEX_URI)
                press_pg.click("#sGo")
                press_pg.wait_for_timeout(250)
                variation = press_pg.evaluate(
                    """() => {
                        const T = __T, G = T.G, opp = Object.keys(G.clubs).find(id => id !== "USR");
                        const best = G.pl.find(p => p.club === "USR" && !p.inj);
                        const base = { d: G.day, opp, big: true, best: best && best.id };
                        const prompts = ["V", "D", "E"].map(o => T.pressQuestions({ ...base, o })[0].q);
                        prompts.push(T.pressQuestions({ ...base, pre: 1 })[0].q);
                        return { uniqueOpenings: new Set(prompts).size, questionCounts: prompts.map((_, i) => T.pressQuestions({
                            ...base, o: ["V", "D", "E"][i % 3], pre: i === 3 ? 1 : 0,
                        }).length) };
                    }"""
                )
                assert variation["uniqueOpenings"] == 4, f"Press topics did not adapt to context: {variation}"
                assert min(variation["questionCounts"]) >= 3, f"Press conference needs a fuller exchange: {variation}"
                opened = press_pg.evaluate(
                    """() => {
                        const T = __T, opp = Object.keys(T.G.clubs).find(id => id !== "USR");
                        const best = T.G.pl.find(p => p.club === "USR" && !p.inj);
                        document.querySelector("#modal").classList.add("hide");
                        T.G.press = { d: T.G.day, o: "V", opp, big: true, best: best && best.id, lab: "Final" };
                        return T.pressOpen();
                    }"""
                )
                assert opened, f"Press conference did not open in {mode}"
                scene = press_pg.evaluate(
                    """() => ({
                        title: document.querySelector(".pcoHead h2")?.textContent,
                        reporter: document.querySelector(".pcoReporter")?.textContent,
                        question: document.querySelector(".pcoQuestion")?.textContent,
                        progress: document.querySelector(".pcoMeta b")?.textContent,
                        answers: document.querySelectorAll(".pcoAnswer").length,
                        stage: document.querySelector(".pcoStage")?.dataset.mood,
                        lights: document.querySelectorAll(".pcoLight").length,
                        coachAnimation: getComputedStyle(document.querySelector(".pcoCoachFigure")).animationName,
                        flashAnimation: getComputedStyle(document.querySelector(".pcoFlash")).animationName,
                        sceneWidth: document.querySelector(".pco").getBoundingClientRect().width,
                    })"""
                )
                assert scene["title"] == "Entrevista coletiva", f"Missing press-conference title: {scene}"
                assert scene["reporter"] and scene["question"], f"Missing reporter or question: {scene}"
                assert scene["progress"].startswith("PERGUNTA 1 DE "), f"Missing question progress: {scene}"
                assert scene["answers"] == 3, f"Expected three answer choices: {scene}"
                assert scene["stage"] and scene["lights"] == 2, f"Missing animated press-room scene: {scene}"
                assert scene["coachAnimation"] == "pcoCoachIdle" and scene["flashAnimation"] == "pcoFlash", (
                    f"Press-room animations are missing: {scene}"
                )
                assert scene["sceneWidth"] <= vp["width"], f"Press scene overflows {mode} viewport: {scene}"
                first_answer = press_pg.locator(".pcoAnswer span").nth(1).inner_text()
                press_pg.locator('#modal:not(.hide) [data-pq="0"]').click()
                next_progress = press_pg.locator(".pcoMeta b").inner_text()
                assert next_progress.startswith("PERGUNTA 2 DE "), f"Press conference did not advance: {next_progress}"
                response = press_pg.locator(".pcoReply span").inner_text()
                gesture = press_pg.locator(".pcoStage").get_attribute("data-gesture")
                assert first_answer in response and gesture == "warm", (
                    f"Press answer was not reflected in the live scene: {response}, {gesture}"
                )
                for _ in range(3):
                    if press_pg.locator('#modal:not(.hide) [data-pq="0"]').count() == 0:
                        break
                    press_pg.locator('#modal:not(.hide) [data-pq="0"]').click()
                assert press_pg.locator("#modal.hide").count() == 1, "Press conference did not close after the final answer"
                life = press_pg.evaluate(
                    """() => {
                        const T = __T, G = T.G, players = G.pl.filter(p => p.club === "USR" && p.age >= 18);
                        if (!G.life.enabled || players.length < 3) throw new Error("Missing sensitive events or test players");
                        const [support, retire, loss] = players;
                        if (!T.lifeRequestHelp(support.id)) throw new Error("Could not schedule confidential support");
                        const help = G.inbox.find(m => m.act && m.act.id === "well" && m.act.pid === support.id);
                        T.evAct(help, true);
                        const caseStarted = !!G.life.cases[support.id];
                        const careerEnded = T.lifeCareerEnd(retire.id, "lesão grave");
                        const died = T.lifeDeath(loss.id, "acidente em deslocamento");
                        const memorial = G.inbox.find(m => m.act && m.act.id === "luto" && !m.done);
                        T.evAct(memorial, true);
                        const startMonth = G.life.cases[support.id].month;
                        const oldRandom = Math.random;
                        try {
                            Math.random = () => .5;
                            for (let m = startMonth + 1; m <= startMonth + 8; m++) T.lifeMonthly(6, m);
                        } finally {
                            Math.random = oldRandom;
                        }
                        G.tab = "clube";
                        T.render();
                        const toggle = document.querySelector('[data-a="lifeToggle"]');
                        if (!toggle) throw new Error("Sensitive-events setting is missing");
                        toggle.click();
                        const disabled = !G.life.enabled;
                        document.querySelector('[data-a="lifeToggle"]').click();
                        return {
                            caseStarted,
                            caseResolved: !G.life.cases[support.id],
                            careerEnded,
                            deathHandled: died && loss.club === "RET",
                            disabled,
                            records: G.life.records.map(r => r.kind),
                        };
                    }"""
                )
                assert life["caseStarted"] and life["caseResolved"], f"Wellbeing support did not progress: {life}"
                assert life["careerEnded"] and life["deathHandled"], f"Serious life events were not recorded: {life}"
                assert life["disabled"], f"Sensitive-event setting did not disable events: {life}"
                assert {"career", "death", "recovery"}.issubset(set(life["records"])), f"Missing life history records: {life}"
                press_ctx.close()

            party_pg = ctx.new_page()
            party_pg.on("pageerror", lambda e, current_mode=mode: errors.append(f"{current_mode} derby party pageerror: {e}"))
            party_pg.goto(INDEX_URI)
            party_pg.click("#sGo")
            party_pg.wait_for_timeout(250)
            party_pg.evaluate(
                """() => {
                    const T = __T, riv = T.rivalsOf("USR");
                    T.socD().n = 3000; T.socD().fx = 1;
                    T.startMatch({ h: "USR", a: riv[0], lab: "Gauchão · clássico de teste" });
                }"""
            )
            party_pg.wait_for_timeout(1500)
            live_party = party_pg.evaluate(
                """() => {
                    const M = __T.M, log = [...document.querySelectorAll('#mLog > *')].map(e => e.textContent).join(' | ');
                    return { festa: !!M.festa, lv: M.festa && M.festa.lv, on: M.festa && M.festa.on, pub: M.pub, soc: M.festa && M.festa.soc,
                             mosaic: /mosaico/.test(log), flareSeats: (M.crowd ? M.crowd.seats.filter(s => s.fl).length : -1) };
                }"""
            )
            assert live_party["festa"] and live_party["lv"] == 3 and live_party["on"], f"Derby party did not start in the live match: {live_party}"
            assert live_party["mosaic"] and live_party["pub"] >= live_party["soc"] > 0, f"Derby party narration/crowd missing: {live_party}"
            party_pg.wait_for_timeout(5500)
            assert party_pg.evaluate("() => !__T.M.festa.on"), "Derby party overlay did not finish"
            party_pg.close()

            ctx.close()
        browser.close()

    if errors:
        print("ERRORS:")
        for e in errors:
            print(" -", e)
        sys.exit(1)
    print("ALL V5.9 CHECKS PASSED")


if __name__ == "__main__":
    run_suite()
