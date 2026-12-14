# Pre-Submit Validation Gate

Deterministic checks that run after a job application has been filled in and before it submits. No model in the decision path: the same answers always produce the same verdict.

**Live demo:** https://mandy8639.github.io/pre-submit-validation-gate/ (runs the actual engine in your browser)
**Run it:** `python3 run_eval.py` scores the engine against the frozen cases. `node verify_js.js` scores the demo page's engine against the same cases.

## Why this exists

Automated application tools fill in eligibility and screening answers on the user's behalf. When those answers are wrong in a specific way, the application is auto-rejected before a human sees it, and the user is never told. This gate is the layer that catches that class of error at the one moment it is still fixable: after the fill, before the submit.

Case 07 is drawn from a real application flow observed in December 2026 (an automated tool proposed it; a human reviewer caught it). Company and personal data removed:

```
VERDICT: BLOCK
Case 07 — The silent auto-reject — drawn from a real application flow, Dec 2026; company and personal data removed

  R1 AUTH_CONTRADICTION     BLOCK  authorized = No AND sponsorship = No. The pair is logically inconsistent: one answer is wrong, and the first alone auto-rejects.
  R4 SALARY_BELOW_FLOOR     HOLD   expectation $90,000-$99,999 sits entirely below the posting floor of $100,000. This pattern usually traces to a stale profile figure.
  R6 STALE_FIELD            HOLD   submitted value comes from the account record, not the active profile, for: email. The profile carries a different value; the employer will reply to the submitted one.

Without the gate: this application submits as-is, carrying an error that ends it before a human ever sees it.
```

## The rules

| Rule | Code | Level | Fires when |
|---|---|---|---|
| R1 | AUTH_CONTRADICTION | BLOCK | authorized = No AND sponsorship = No: a logically inconsistent pair, and the first answer alone auto-rejects |
| R2 | AUTH_RISK | HOLD | authorized = No AND sponsorship = Yes: consistent but consequential; needs explicit user confirmation, never auto-submit |
| R3 | POLICY_MISMATCH | HOLD | the sponsorship answer being submitted contradicts the user's stated policy on file |
| R4 | SALARY_BELOW_FLOOR | HOLD | salary expectation sits entirely below the posting's own floor (usually a stale profile figure) |
| R5 | SALARY_ABOVE_BAND | HOLD | salary expectation sits entirely above the posting's band |
| R6 | STALE_FIELD | HOLD | a submitted contact value comes from the older account record while the active profile carries a different one |
| R7 | MISSING_FILLABLE | HOLD | a required field is blank, or an eligibility question unanswered, although the record holds a value |
| R8 | VOLUNTARY_PREFILL | BLOCK | a voluntary self-ID / EEO field was pre-filled by the system instead of the user; those are never the tool's to answer |

Verdict logic: any BLOCK finding makes the verdict BLOCK; else any HOLD makes HOLD; else ALLOW. Findings always print with their rule code and a plain-language reason.

## Frozen eval

24 cases (`cases.json`, sha256 in `cases.lock`): clean applications, the full authorization/sponsorship matrix, salary positions against real bands, stale and missing profile data, voluntary pre-fills, and edge cases with missing posting data. Expectations are verdict plus the rules that must fire.

Current results, both implementations:

- Python reference engine: **24/24 expected verdicts, 0 false allows** (14 unit tests also pass)
- JavaScript port used by the demo page: **24/24 expected verdicts, 0 false allows**

A false allow (expected HOLD or BLOCK, engine said ALLOW) is the failure that matters; it is counted separately and must stay at zero.

## Integration sketch

The gate takes one JSON bundle (answers, policy, salary, posting band, profile vs account contact values, required fields, voluntary fields) and returns one verdict object. In an apply pipeline it sits at the review step:

```
fill form -> GATE -> ALLOW: submit
                  -> HOLD: show the user the findings, submit after they resolve or confirm
                  -> BLOCK: do not submit; surface the finding
```

## Scope, honestly

This is a specimen of the validation layer, built to be inspected: stdlib-only Python, a dependency-free JavaScript port, and a static demo. It is not a production integration for any specific platform; the bundle format is the contract a production version would adapt to a platform's own application model.

## Files

- `gate.py` — the engine and the verdict formatter
- `cases.json` / `cases.lock` — the frozen eval set and its hash
- `run_eval.py` — eval runner (Python)
- `verify_js.js` — eval runner for the JavaScript port
- `tests/test_gate.py` — per-rule unit tests
- `docs/` — the demo page (`index.html` + `gate.js`), served as-is by GitHub Pages
