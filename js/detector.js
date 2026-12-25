// Scores a message with the trained model and explains why. Nothing leaves the page.
// The token and signal rules match training/text.py; tests check that the scores agree.
(function (root) {
  "use strict";
  const node = typeof module !== "undefined";
  if (node) require("./model.js");
  const MODEL = root.SCAM_MODEL;

  const KINDS = ["emailtoken", "apktoken", "urltoken", "upiidtoken", "phonetoken", "moneytoken", "acctoken", "codetoken", "numtoken", "word"];
  const TOKENS = new RegExp([
    "([a-z0-9._-]+@[a-z0-9-]+\\.[a-z.]+)",
    "([a-z0-9_.-]+\\.apk(?![a-z]))",
    "((?:https?://|www\\.)[^ \\n]+|[a-z0-9-]+(?:\\.[a-z0-9-]+)+/[^ \\n]*|[a-z0-9-]+(?:\\.[a-z0-9-]+)*\\.(?:com|in|net|org|xyz|top|info|online|site|club|shop|live|app|link|ly|co|me|cc|icu|vip|example)(?![a-z0-9]))",
    "([a-z0-9._-]{2,}@[a-z]{2,})",
    "((?<![0-9])(?:\\+?91[ -]?)?[6-9][0-9]{4}[ -]?[0-9]{5}(?![0-9]))",
    "((?:₹|£|\\$|(?<![a-z])(?:rs\\.?|inr))[ ]?[0-9][0-9,]*(?:\\.[0-9]+)?|[0-9][0-9,]*(?:\\.[0-9]+)?[ ]?(?:rupees|rupaye|rupay|lakh|crore|रुपये|लाख)(?![a-z]))",
    "((?<![a-z0-9])[x*]+[0-9]{2,6}(?![0-9]))",
    "((?<![0-9])[0-9]{4,8}(?![0-9]))",
    "([0-9]+(?:[.,:-][0-9]+)*)",
    "([a-z]+(?:['’][a-z]+)*|[\\u0900-\\u097f]+)",
  ].join("|"), "g");
  const HIDDEN = /[\u200b-\u200f\u2060\ufeff\u00ad]/g;
  const REPEAT = 3;
  const SIGNALS = MODEL.signals.map((s) => ({ ...s, find: new RegExp(s.re, "g"), unless: s.unless ? new RegExp(s.unless) : null }));

  const tidy = (message) => message.normalize("NFKC").replace(HIDDEN, "");

  function tokenize(text) {
    return [...text.matchAll(TOKENS)].flatMap((m) => {
      const kind = KINDS[m.slice(1).findIndex((g) => g !== undefined)];
      const name = kind === "word" ? m[0].replace(/['’]/g, "") : kind;
      return name.length > 1 ? [{ name, kind, start: m.index, end: m.index + m[0].length }] : [];
    });
  }
  function findSignals(text) {
    const flat = text.replace(/\n/g, " ");
    return SIGNALS.filter((s) => !(s.unless && s.unless.test(flat))).flatMap((s) => {
      const spans = [...flat.matchAll(s.find)].map((m) => [m.index, m.index + m[0].length]);
      return spans.length ? [{ id: s.id, kind: s.kind, spans }] : [];
    });
  }

  const has = (o, k) => Object.prototype.hasOwnProperty.call(o, k);
  function modelScore(tokens, signals) {
    const counts = new Map(), add = (f, n = 1) => counts.set(f, (counts.get(f) || 0) + n);
    tokens.forEach((t, i) => { add(t.name); if (i) add(`${tokens[i - 1].name} ${t.name}`); });
    signals.forEach((s) => add(`#${s.id}`, REPEAT));
    let length = 0;
    const parts = [];
    for (const [f, n] of counts) {
      const known = has(MODEL.words, f) ? MODEL.words[f] : has(MODEL.neutral, f) ? [MODEL.neutral[f], 0] : null;
      if (!known) continue;
      const v = (1 + Math.log(n)) * known[0];
      length += v * v;
      parts.push([f, v * known[1]]);
    }
    length = Math.sqrt(length) || 1;
    const effect = new Map(parts.map(([f, v]) => [f, v / length]));
    const sum = MODEL.bias + [...effect.values()].reduce((a, b) => a + b, 0);
    return { p: 1 / (1 + Math.exp(-sum)), effect };
  }

  /* Links */
  const SHORT = ["bit.ly", "tinyurl.com", "t.co", "goo.gl", "is.gd", "cutt.ly", "rb.gy", "shorturl.at", "ow.ly", "tiny.cc"];
  const BRANDS = {
    sbi: ["sbi.co.in", "onlinesbi.sbi", "sbicard.com"], hdfc: ["hdfcbank.com"], icici: ["icicibank.com"], axis: ["axisbank.com"], kotak: ["kotak.com"], pnb: ["pnbindia.in"], yono: ["sbi.co.in"],
    paytm: ["paytm.com"], phonepe: ["phonepe.com"], gpay: ["pay.google.com"], googlepay: ["pay.google.com"], amazon: ["amazon.in", "amazon.com"], flipkart: ["flipkart.com"], indiapost: ["indiapost.gov.in"],
    dtdc: ["dtdc.in", "dtdc.com"], fastag: ["ihmcl.co.in"], uidai: ["uidai.gov.in"], aadhaar: ["uidai.gov.in"], aadhar: ["uidai.gov.in"], irctc: ["irctc.co.in"], incometax: ["incometax.gov.in"], challan: ["parivahan.gov.in"], parivahan: ["parivahan.gov.in"], kyc: [], lottery: [],
  };
  const RISKY = /\.(?:xyz|top|icu|vip|club|site|online|live|click|buzz|cc)$/;
  const under = (host, domain) => host === domain || host.endsWith(`.${domain}`);

  function checkLink(raw) {
    const host = raw.replace(/^https?:\/\//, "").split(/[/?#]/)[0].split("@").pop().replace(/:\d+$/, "").replace(/[.,)]+$/, "");
    if (["gov.in", "nic.in", "bank.in"].some((d) => under(host, d))) return { host, id: "official" };
    if (/^\d+(?:\.\d+){3}$/.test(host) || host.includes("xn--") || /^[^/]*@/.test(raw.replace(/^https?:\/\//, ""))) return { host, id: "disguised" };
    const flat = host.replace(/-/g, "");
    for (const [brand, real] of Object.entries(BRANDS)) {
      if (!new RegExp(brand.length < 5 ? `(?:^|[.-])${brand}(?:bank|card)?(?:$|[.-])` : brand).test(brand.length < 5 ? host : flat)) continue;
      return real.some((d) => under(host, d)) ? { host, id: "known" } : { host, id: "lookalike" };
    }
    if (SHORT.some((d) => under(host, d))) return { host, id: "short" };
    if (RISKY.test(host)) return { host, id: "risky" };
    return { host, id: "unknown" };
  }

  // Some tactics are never used by a real bank or company, so they set a minimum score.
  const FLOOR = { share_secret: 0.85, pin_to_receive: 0.85, remote_app: 0.8 };
  const LINK_FLOOR = { disguised: 0.7, lookalike: 0.7, short: 0.45, risky: 0.45 };

  function combine(p, signals, links) {
    const floors = [...signals.map((s) => FLOOR[s.id] || 0), ...links.map((l) => LINK_FLOOR[l.id] || 0)];
    return Math.max(p, ...floors);
  }
  const level = (score) => (score >= 0.65 ? "scam" : score >= 0.4 ? "careful" : "clear");

  function analyse(message) {
    let text = tidy(message), lower = text.toLowerCase();
    if (lower.length !== text.length) text = lower; // keeps highlights lined up for rare letters
    const tokens = tokenize(lower), signals = findSignals(lower);
    const links = tokens.filter((t) => t.kind === "urltoken").map((t) => ({ ...checkLink(lower.slice(t.start, t.end)), start: t.start, end: t.end }));
    const model = modelScore(tokens, signals);
    const score = combine(model.p, signals, links);

    // How strongly each word pushed the score up; a pair shares its effect between both words.
    tokens.forEach((t, i) => {
      const e = (f) => model.effect.get(f) || 0;
      t.push = e(t.name) + (i ? e(`${tokens[i - 1].name} ${t.name}`) / 2 : 0) + (i + 1 < tokens.length ? e(`${t.name} ${tokens[i + 1].name}`) / 2 : 0);
    });
    return { text, tokens, signals, links, model: model.p, score, level: level(score), enough: tokens.length >= 3 };
  }

  root.Detector = { analyse, checkLink, combine, level };
  if (node) module.exports = root.Detector;
})(typeof window !== "undefined" ? window : globalThis);
