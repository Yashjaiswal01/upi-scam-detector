// Adds the app's own rules to the model's scores, then writes reports/results.json.
const fs = require("fs");
const path = require("path");
const D = require("../js/detector.js");
const rows = JSON.parse(fs.readFileSync(path.join(__dirname, "../reports/predictions.json")));
const out = {};
for (const test of [...new Set(rows.map((r) => r.test))]) {
  const set = rows.filter((r) => r.test === test);
  const full = (r) => { if (!r.text) return r.p; const a = D.analyse(r.text); return D.combine(r.p, a.signals, a.links); };
  const count = (label, score) => {
    const n = { total: 0, scam: 0, careful: 0, clear: 0 };
    for (const r of set) if (r.label === label) { n.total++; n[D.level(score(r))]++; }
    return n;
  };
  const appOnly = test !== "uci" && test !== "holdout_public_data_only";
  out[test] = { scams: count(1, appOnly ? full : (r) => r.p), genuine: count(0, appOnly ? full : (r) => r.p) };
  if (test === "holdout" && process.argv.includes("--show")) for (const r of set) { const l = D.level(full(r)); if ((l === "clear") === !!r.label || (!r.label && l !== "clear")) console.log(r.label ? "scam   " : "genuine", l, full(r).toFixed(2), r.text); }
}
fs.writeFileSync(path.join(__dirname, "../reports/results.json"), JSON.stringify(out, null, 2) + "\n");
console.log(Object.entries(out).map(([k, v]) => `${k}: scams ${JSON.stringify(v.scams)} genuine ${JSON.stringify(v.genuine)}`).join("\n"));
