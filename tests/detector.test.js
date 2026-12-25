const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const D = require("../js/detector.js");
const at = (f) => path.join(__dirname, "..", f);
const level = (m) => D.analyse(m).level;

test("browser scores match the Python model", () => {
  for (const r of JSON.parse(fs.readFileSync(at("tests/python_scores.json")))) {
    assert.ok(Math.abs(D.analyse(r.text).model - r.p) < 0.01, r.text);
  }
});

test("published results are the real results", () => {
  const { holdout } = JSON.parse(fs.readFileSync(at("reports/results.json")));
  const rows = fs.readFileSync(at("data/holdout_messages.tsv"), "utf8").trim().split("\n").slice(1).map((l) => l.split("\t"));
  const flagged = (label) => rows.filter((r) => r[0] === label && level(r[2]) !== "clear").length;
  assert.equal(flagged("scam"), holdout.scams.scam + holdout.scams.careful);
  assert.equal(flagged("genuine"), holdout.genuine.scam + holdout.genuine.careful);
});

test("the most dangerous requests are always called scams", () => {
  for (const m of [
    "Please share your OTP to finish the process", "Enter your UPI PIN to receive Rs 500", "Install AnyDesk and I will help you", "ओटीपी बताएं तभी पैसे आएंगे", "Apna OTP bhejiye",
  ]) assert.equal(level(m), "scam", m);
});

test("safety advice is not mistaken for a request", () => {
  for (const m of ["482913 is your OTP. Do not share it with anyone", "Never enter your UPI PIN to receive money", "इसे किसी के साथ साझा न करें। आपका ओटीपी 448201 है"]) {
    assert.ok(!D.analyse(m).signals.some((s) => s.id === "share_secret" || s.id === "pin_to_receive"), m);
    assert.equal(level(m), "clear", m);
  }
});

test("links are read correctly", () => {
  const cases = {
    "https://www.onlinesbi.sbi/login": "known", "https://sbi.bank.in": "official", "https://uidai.gov.in/x": "official", "http://sbi-kyc.top": "lookalike", "http://sbi.co.in.verify.top/a": "lookalike",
    "http://hdfcbank.com.login.xyz": "lookalike", "http://bank.in.evil.top": "risky", "bit.ly/abc": "short", "http://10.2.3.4/pay": "disguised", "http://sbi.co.in@evil.top/": "disguised", "http://xn--pytm-xyz.com": "disguised",
    "https://amazon.in/orders": "known", "https://mycollege.edu": "unknown", "http://sbiology.org": "unknown",
  };
  for (const [url, id] of Object.entries(cases)) assert.equal(D.checkLink(url).id, id, url);
});

test("hidden characters and fancy letters do not help scammers", () => {
  assert.equal(D.analyse("Share your O\u200bT\u200bP now").level, "scam");
  assert.equal(D.analyse("Share your 𝗢𝗧𝗣 now").level, "scam");
});

test("odd input is handled", () => {
  for (const m of ["", "   ", "ok", "constructor __proto__ toString hasOwnProperty", "İ".repeat(50), "a".repeat(3000), "share ".repeat(500), "😀😀😀"]) {
    const a = D.analyse(m);
    assert.ok(a.score >= 0 && a.score <= 1);
    for (const s of a.signals) for (const [b, e] of s.spans) assert.ok(b < e && e <= a.text.length);
  }
  assert.equal(D.analyse("ok").enough, false);
});

test("English and Hindi text cover the same things", () => {
  global.window = {};
  require("../js/words.js");
  const { WORDS, QUIZ, EXAMPLES } = global.window;
  const shape = (o) => (Array.isArray(o) ? o.length : typeof o === "object" ? Object.fromEntries(Object.keys(o).sort().map((k) => [k, shape(o[k])])) : "text");
  assert.deepEqual(shape(WORDS.en), shape(WORDS.hi));
  for (const s of JSON.parse(fs.readFileSync(at("data/signals.json")))) assert.ok(WORDS.en.sig[s.id], s.id);
  assert.equal(QUIZ.length, 8); assert.equal(EXAMPLES.length, WORDS.en.ex.length);
  assert.deepEqual(EXAMPLES.map(level), ["scam", "scam", "clear", "scam", "scam"]);
});
