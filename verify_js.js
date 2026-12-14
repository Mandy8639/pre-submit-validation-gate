// Scores the JavaScript port in docs/gate.js against the same frozen cases.
const fs = require("fs");
const { evaluate } = require("./docs/gate.js");
const data = JSON.parse(fs.readFileSync("cases.json", "utf8"));
let passed = 0, falseAllows = 0;
for (const c of data.cases) {
  const r = evaluate(c.bundle);
  const fired = r.findings.map((f) => f.rule);
  const ok = r.verdict === c.expected_verdict && c.expected_rules.every((x) => fired.includes(x));
  if (r.verdict === "ALLOW" && c.expected_verdict !== "ALLOW") falseAllows++;
  if (ok) passed++;
  else console.log(`MISS case ${c.id}: expected ${c.expected_verdict} ${c.expected_rules}, got ${r.verdict} ${fired}`);
}
console.log(`JS port vs frozen eval v${data.version}: ${passed}/${data.cases.length} expected verdicts, ${falseAllows} false allows`);
process.exit(passed === data.cases.length && falseAllows === 0 ? 0 : 1);
