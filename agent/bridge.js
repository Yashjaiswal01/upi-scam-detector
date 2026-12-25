// Lets Python use js/detector.js, so the link and tactic rules live in one place.
// Reads {"messages": [...]} or {"link": "..."} from stdin and writes JSON to stdout.
const D = require("../js/detector.js");
const input = JSON.parse(require("fs").readFileSync(0, "utf8"));
const out = input.link !== undefined
  ? D.checkLink(input.link.trim().toLowerCase())
  : input.messages.map((m) => {
      const a = D.analyse(m);
      return { score: a.score, level: a.level, tactics: a.signals.map((s) => s.id), links: a.links.map((l) => ({ host: l.host, id: l.id })) };
    });
process.stdout.write(JSON.stringify(out));
