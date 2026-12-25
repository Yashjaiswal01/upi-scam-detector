// Page behaviour: checking, highlights, language and the quiz.
(function () {
  "use strict";
  const $ = (id) => document.getElementById(id);
  const el = (tag, cls, ...kids) => { const e = document.createElement(tag); if (cls) e.className = cls; e.append(...kids); return e; };
  const store = { get(k) { try { return localStorage.getItem(k); } catch { return null; } }, set(k, v) { try { localStorage.setItem(k, v); } catch { /* not saved */ } } };
  let lang = store.get("lang") === "hi" ? "hi" : "en";
  let checked = "";
  const t = () => WORDS[lang];

  /* Verdict signs: warning triangles, and a plain information sign. Never a green tick, because "no signs" is not "safe". */
  function sign(level) {
    const box = el("div", "sign");
    box.innerHTML = level === "clear"
      ? '<svg viewBox="0 0 64 60" aria-hidden="true"><circle cx="32" cy="30" r="26" class="disc"/><path d="M32 27v16M32 17v.1" class="mark light"/></svg>'
      : '<svg viewBox="0 0 64 60" aria-hidden="true"><path d="M32 6 59 53H5Z" class="tri"/><path d="M32 23v14M32 45v.1" class="mark"/></svg>';
    return box;
  }

  // Marks each tactic, link and strongly weighted word in the message.
  function highlight(a) {
    const paint = new Array(a.text.length).fill(null);
    const fill = (s, e, cls, name, force) => { for (let i = s; i < e; i++) if (force || !paint[i]) paint[i] = { cls, name }; };
    const order = [...a.signals.filter((s) => s.kind === "danger"), ...a.signals.filter((s) => s.kind === "warn")];
    for (const s of order) for (const [b, e] of s.spans) {
      const touched = a.tokens.filter((k) => k.start < e && k.end > b); // whole words, never half of one
      fill(Math.min(b, ...touched.map((k) => k.start)), Math.max(e, ...touched.map((k) => k.end)), s.kind, t().sig[s.id][0]);
    }
    for (const l of a.links) if (!["official", "known"].includes(l.id)) fill(l.start, l.end, l.id === "unknown" ? "warn" : "danger", t().links, true);
    if (a.level !== "clear") for (const k of a.tokens) if (k.push > 0.25) fill(k.start, k.end, "word", "");
    const p = el("p", "marked");
    p.dir = "auto";
    for (let i = 0; i < a.text.length;) {
      let j = i + 1;
      const same = (x, y) => (x && x.cls + x.name) === (y && y.cls + y.name);
      while (j < a.text.length && same(paint[i], paint[j])) j++;
      const part = a.text.slice(i, j);
      if (paint[i]) { const m = el("mark", paint[i].cls, part); if (paint[i].name) m.title = paint[i].name; p.append(m); } else p.append(part);
      i = j;
    }
    return p;
  }

  const list = (tag, items) => el(tag, "", ...items.map((x) => el("li", "", x)));
  function show() {
    const box = $("result"), w = t();
    box.className = "result";
    if (!checked.trim()) return box.replaceChildren(el("h2", "", w.empty_title), el("p", "", w.empty));
    const a = Detector.analyse(checked);
    if (!a.enough) return box.replaceChildren(el("h2", "", w.empty_title), el("p", "", w.short));
    box.classList.add(a.level);
    const score = Math.min(99, Math.max(1, Math.round(a.score * 100)));
    const meter = el("div", "meter"), pin = el("b");
    pin.style.left = `${score}%`; meter.append(pin); meter.setAttribute("aria-hidden", "true");
    const bad = a.signals.filter((s) => s.kind !== "good").sort((x, y) => (x.kind === "warn") - (y.kind === "warn")), good = a.signals.filter((s) => s.kind === "good");
    const kids = [
      el("div", "verdict", sign(a.level), el("div", "", el("h2", "", a.level === "clear" ? w.clear_v : w[a.level]), el("p", "", w[`${a.level}_s`]))),
      el("p", "score", `${w.meter}: `, ...(lang === "hi" ? [`${w.of} `, el("strong", "", String(score))] : [el("strong", "", String(score)), ` ${w.of}`])), meter,
      el("h3", "", w.marked), highlight(a),
    ];
    if (bad.length) {
      kids.push(el("h3", "", w.why), el("ul", "why", ...bad.map((s) => el("li", s.kind, el("strong", "", w.sig[s.id][0]), el("span", "", w.sig[s.id][1])))));
    } else if (a.level !== "clear" && !a.links.length) kids.push(el("p", "", w.words_only));
    if (a.links.length) kids.push(el("h3", "", w.links), list("ul", a.links.map((l) => `${l.host} ${w.link[l.id]}`)));
    if (good.length && a.level !== "scam") kids.push(el("h3", "", w.good), list("ul", good.map((s) => w.sig[s.id])));
    kids.push(el("h3", "", w.todo), list("ol", w[`do_${a.level}`]));
    if (a.level !== "clear") {
      const s = el("a", "share", w.share);
      s.href = `https://wa.me/?text=${encodeURIComponent(w.share_text)}`; s.target = "_blank"; s.rel = "noopener"; // shares a general warning, never the message
      kids.push(s);
    }
    box.replaceChildren(...kids);
  }
  function check(scroll) {
    checked = $("message").value;
    show();
    if (scroll && matchMedia("(max-width: 56rem)").matches) $("result").scrollIntoView({ behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
  }
  let timer;
  $("message").addEventListener("input", () => { clearTimeout(timer); timer = setTimeout(() => check(false), 350); });
  $("message").addEventListener("keydown", (e) => { if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) check(true); });
  $("run").onclick = () => { check(true); if (!checked.trim()) $("message").focus(); };
  $("clear").onclick = () => { $("message").value = ""; check(false); $("message").focus(); };

  /* Quiz */
  let game = null;
  function shuffle(a) { for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [a[i], a[j]] = [a[j], a[i]]; } return a; }
  const start = () => { game = { order: shuffle([...QUIZ.keys()]), at: 0, right: 0, answer: null }; };
  const put = (s, a, b) => s.replace("{a}", a).replace("{b}", b);
  function button(text, cls, act) { const b = el("button", cls, text); b.type = "button"; b.onclick = act; return b; }
  function drawQuiz(focus) {
    const w = t(), box = $("quiz"), n = QUIZ.length, kids = [el("h1", "", w.q_title)];
    if (game.at >= n) {
      kids.push(el("p", "final", put(w.q_score, game.right, n)), el("p", "", w.q_msg[game.right === n ? 2 : game.right >= 6 ? 1 : 0]), button(w.q_again, "main", () => { start(); drawQuiz(true); }));
    } else {
      const [text, scam, en, hi] = QUIZ[game.order[game.at]];
      if (!game.at && game.answer === null) kids.push(el("p", "", w.q_intro));
      kids.push(el("p", "quiet", put(w.q_of, game.at + 1, n)), el("blockquote", "", text));
      if (game.answer === null) {
        const pick = (v) => { game.answer = v; if (v === scam) game.right++; drawQuiz(true); };
        kids.push(el("div", "row", button(w.q_scam, "main", () => pick(1)), button(w.q_real, "main alt", () => pick(0))));
      } else {
        const r = el("div", `answer ${scam ? "scam" : "clear"}`, el("p", "", el("strong", "", `${game.answer === scam ? w.q_right : w.q_wrong} ${w.q_was[scam]}`)), el("p", "", lang === "hi" ? hi : en));
        r.setAttribute("role", "status");
        kids.push(r, button(game.at + 1 === n ? w.q_end : w.q_next, "main", () => { game.at++; game.answer = null; drawQuiz(true); }));
      }
    }
    box.replaceChildren(...kids);
    if (focus) (box.querySelector("button.main") || box).focus();
  }

  function open(quiz) {
    $("check").hidden = quiz; $("quiz").hidden = !quiz;
    $("go-check").toggleAttribute("aria-current", !quiz); $("go-quiz").toggleAttribute("aria-current", quiz);
    scrollTo(0, 0);
  }
  $("go-check").onclick = () => open(false);
  $("go-quiz").onclick = () => open(true);

  function draw() {
    const w = t();
    document.documentElement.lang = lang;
    for (const e of document.querySelectorAll("[data-t]")) e.textContent = w[e.dataset.t];
    $("lang").textContent = w.other; $("lang").lang = lang === "en" ? "hi" : "en";
    $("examples").replaceChildren(...EXAMPLES.map((m, i) => button(w.ex[i], "", () => { $("message").value = m; check(true); })));
    show(); drawQuiz();
  }
  $("lang").onclick = () => { lang = lang === "en" ? "hi" : "en"; store.set("lang", lang); draw(); };
  start(); draw();
})();
