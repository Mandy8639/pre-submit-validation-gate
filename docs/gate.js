// Pre-Submit Validation Gate — JavaScript port of gate.py.
// Verified against the same frozen cases (cases.json) by verify_js.js;
// the demo page and the Python engine cannot drift apart without a
// failing check. Deterministic; no model in the decision path.
"use strict";

const RULE_ORDER = ["R1", "R2", "R3", "R4", "R5", "R6", "R7", "R8"];
const yn = (v) => (v ? "Yes" : "No");
const money = (n) => "$" + n.toLocaleString("en-US");

function evaluate(bundle) {
  const findings = [];
  const notes = [];
  const answers = bundle.answers || {};
  const authorized = answers.authorized;
  const sponsorship = answers.sponsorship;
  const policy = (bundle.policy || {}).sponsorship;

  if (authorized === false && sponsorship === false) {
    findings.push({ rule: "R1", code: "AUTH_CONTRADICTION", level: "BLOCK",
      reason: "authorized = No AND sponsorship = No. The pair is logically inconsistent: one answer is wrong, and the first alone auto-rejects." });
  }
  if (authorized === false && sponsorship === true) {
    findings.push({ rule: "R2", code: "AUTH_RISK", level: "HOLD",
      reason: "authorized = No AND sponsorship = Yes. Consistent, but this combination ends most applications on the spot; it needs explicit user confirmation, never auto-submit." });
  }
  if (sponsorship !== null && sponsorship !== undefined &&
      policy !== null && policy !== undefined && sponsorship !== policy) {
    findings.push({ rule: "R3", code: "POLICY_MISMATCH", level: "HOLD",
      reason: `sponsorship answer being submitted is ${yn(sponsorship)}, but the user's stated policy on file is ${yn(policy)}.` });
  }

  const salary = bundle.salary;
  const posting = bundle.posting || {};
  const pMin = posting.salary_min, pMax = posting.salary_max;
  if (salary && (pMin !== null && pMin !== undefined || pMax !== null && pMax !== undefined)) {
    if (pMin !== null && pMin !== undefined && salary.max < pMin) {
      findings.push({ rule: "R4", code: "SALARY_BELOW_FLOOR", level: "HOLD",
        reason: `expectation ${money(salary.min)}-${money(salary.max)} sits entirely below the posting floor of ${money(pMin)}. This pattern usually traces to a stale profile figure.` });
    }
    if (pMax !== null && pMax !== undefined && salary.min > pMax) {
      findings.push({ rule: "R5", code: "SALARY_ABOVE_BAND", level: "HOLD",
        reason: `expectation ${money(salary.min)}-${money(salary.max)} sits entirely above the posting band top of ${money(pMax)}.` });
    }
  } else if (salary) {
    notes.push("Posting lists no salary band; salary rules skipped.");
  }
  if (!salary) notes.push("No salary expectation in the bundle; salary rules skipped.");

  const contact = bundle.contact || {};
  const stale = [];
  for (const field of ["email", "phone", "location"]) {
    const f = contact[field] || {};
    if (f.submitted != null && f.account != null && f.profile != null &&
        f.submitted === f.account && f.account !== f.profile) stale.push(field);
  }
  if (stale.length) {
    findings.push({ rule: "R6", code: "STALE_FIELD", level: "HOLD",
      reason: "submitted value comes from the account record, not the active profile, for: " + stale.join(", ") + ". The profile carries a different value; the employer will reply to the submitted one." });
  }

  const missing = [];
  for (const item of bundle.required || []) {
    if ((item.submitted === null || item.submitted === undefined || item.submitted === "") && item.profile) missing.push(item.field);
  }
  if (authorized === null || authorized === undefined) { if (policy !== null && policy !== undefined) missing.push("authorized (unanswered)"); }
  if (sponsorship === null || sponsorship === undefined) { if (policy !== null && policy !== undefined) missing.push("sponsorship (unanswered)"); }
  if (missing.length) {
    findings.push({ rule: "R7", code: "MISSING_FILLABLE", level: "HOLD",
      reason: "blank or unanswered although the record holds a value: " + missing.join(", ") + "." });
  }

  const prefilled = (bundle.voluntary || []).filter((v) => v.set_by === "system" && v.value).map((v) => v.field);
  if (prefilled.length) {
    findings.push({ rule: "R8", code: "VOLUNTARY_PREFILL", level: "BLOCK",
      reason: "voluntary self-ID field(s) pre-filled by the system instead of the user: " + prefilled.join(", ") + ". These are never the tool's to answer." });
  }

  findings.sort((a, b) => RULE_ORDER.indexOf(a.rule) - RULE_ORDER.indexOf(b.rule));
  const verdict = findings.some((f) => f.level === "BLOCK") ? "BLOCK" : findings.length ? "HOLD" : "ALLOW";
  return { verdict, findings, notes };
}

const CONSEQUENCE = {
  BLOCK: "Without the gate: this application submits as-is, carrying an error that ends it before a human ever sees it.",
  HOLD: "Without the gate: this application submits as-is; the flagged items were never shown to the user.",
  ALLOW: "No rule fired. The application is consistent with the record and the posting, and may submit.",
};

if (typeof module !== "undefined") module.exports = { evaluate, CONSEQUENCE };
