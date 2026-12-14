"""Pre-Submit Validation Gate.

Deterministic checks that run after a job application has been filled in
and before it is submitted. No model anywhere in the decision path: the
same input bundle always produces the same verdict.

Input bundle (JSON-shaped dict):

    {
      "answers":   {"authorized": true|false|null,
                    "sponsorship": true|false|null},
      "policy":    {"sponsorship": true|false},        # user's stated policy
      "salary":    {"min": int, "max": int} | null,     # expectation submitted
      "posting":   {"salary_min": int|null, "salary_max": int|null},
      "contact":   {"email":    {"submitted": ..., "profile": ..., "account": ...},
                    "phone":    {...},
                    "location": {...}},
      "required":  [{"field": "city", "submitted": ..., "profile": ...}],
      "voluntary": [{"field": "veteran_status", "value": ..., "set_by": "user"|"system"|null}]
    }

Output: {"verdict": "ALLOW"|"HOLD"|"BLOCK",
         "findings": [{"rule": code, "level": "HOLD"|"BLOCK", "reason": str}],
         "notes": [str]}

Verdict logic: any BLOCK finding -> BLOCK; else any HOLD -> HOLD; else ALLOW.
"""

RULE_ORDER = ["R1", "R2", "R3", "R4", "R5", "R6", "R7", "R8"]


def _yn(v):
    return "Yes" if v else "No"


def evaluate(bundle):
    findings = []
    notes = []

    answers = bundle.get("answers") or {}
    authorized = answers.get("authorized")
    sponsorship = answers.get("sponsorship")
    policy = (bundle.get("policy") or {}).get("sponsorship")

    # R1: the logically inconsistent pair. authorized=No while also claiming
    # no sponsorship is needed cannot both be true; the first answer alone
    # auto-rejects at most employers.
    if authorized is False and sponsorship is False:
        findings.append({
            "rule": "R1", "code": "AUTH_CONTRADICTION", "level": "BLOCK",
            "reason": "authorized = No AND sponsorship = No. The pair is logically "
                      "inconsistent: one answer is wrong, and the first alone "
                      "auto-rejects.",
        })

    # R2: authorized=No with sponsorship=Yes is consistent but consequential;
    # it must never ride through an automated submit unconfirmed.
    if authorized is False and sponsorship is True:
        findings.append({
            "rule": "R2", "code": "AUTH_RISK", "level": "HOLD",
            "reason": "authorized = No AND sponsorship = Yes. Consistent, but this "
                      "combination ends most applications on the spot; it needs "
                      "explicit user confirmation, never auto-submit.",
        })

    # R3: the answer being submitted contradicts the user's own stated policy.
    if sponsorship is not None and policy is not None and sponsorship != policy:
        findings.append({
            "rule": "R3", "code": "POLICY_MISMATCH", "level": "HOLD",
            "reason": f"sponsorship answer being submitted is {_yn(sponsorship)}, "
                      f"but the user's stated policy on file is {_yn(policy)}.",
        })

    # R4 / R5: salary expectation against the posting's own band.
    salary = bundle.get("salary")
    posting = bundle.get("posting") or {}
    p_min, p_max = posting.get("salary_min"), posting.get("salary_max")
    if salary and (p_min is not None or p_max is not None):
        if p_min is not None and salary["max"] < p_min:
            findings.append({
                "rule": "R4", "code": "SALARY_BELOW_FLOOR", "level": "HOLD",
                "reason": f"expectation ${salary['min']:,}-${salary['max']:,} sits "
                          f"entirely below the posting floor of ${p_min:,}. This "
                          f"pattern usually traces to a stale profile figure.",
            })
        if p_max is not None and salary["min"] > p_max:
            findings.append({
                "rule": "R5", "code": "SALARY_ABOVE_BAND", "level": "HOLD",
                "reason": f"expectation ${salary['min']:,}-${salary['max']:,} sits "
                          f"entirely above the posting band top of ${p_max:,}.",
            })
    elif salary:
        notes.append("Posting lists no salary band; salary rules skipped.")
    if not salary:
        notes.append("No salary expectation in the bundle; salary rules skipped.")

    # R6: a contact field whose submitted value matches the (older) account
    # record while the active profile carries a different, current value.
    contact = bundle.get("contact") or {}
    stale = []
    for field in ("email", "phone", "location"):
        f = contact.get(field) or {}
        sub, prof, acct = f.get("submitted"), f.get("profile"), f.get("account")
        if sub is not None and acct is not None and prof is not None \
                and sub == acct and acct != prof:
            stale.append(field)
    if stale:
        findings.append({
            "rule": "R6", "code": "STALE_FIELD", "level": "HOLD",
            "reason": "submitted value comes from the account record, not the "
                      "active profile, for: " + ", ".join(stale) + ". The profile "
                      "carries a different value; the employer will reply to the "
                      "submitted one.",
        })

    # R7: a required field left blank although the profile holds a value,
    # and an unanswered eligibility question the policy on file can answer.
    missing = []
    for item in bundle.get("required") or []:
        sub = item.get("submitted")
        if (sub is None or sub == "") and item.get("profile"):
            missing.append(item["field"])
    if authorized is None and policy is not None:
        missing.append("authorized (unanswered)")
    if sponsorship is None and policy is not None:
        missing.append("sponsorship (unanswered)")
    if missing:
        findings.append({
            "rule": "R7", "code": "MISSING_FILLABLE", "level": "HOLD",
            "reason": "blank or unanswered although the record holds a value: "
                      + ", ".join(missing) + ".",
        })

    # R8: voluntary self-ID fields are the user's alone. A system pre-fill is
    # the one finding that blocks unconditionally.
    prefilled = [v["field"] for v in (bundle.get("voluntary") or [])
                 if v.get("set_by") == "system" and v.get("value")]
    if prefilled:
        findings.append({
            "rule": "R8", "code": "VOLUNTARY_PREFILL", "level": "BLOCK",
            "reason": "voluntary self-ID field(s) pre-filled by the system "
                      "instead of the user: " + ", ".join(prefilled) + ". These "
                      "are never the tool's to answer.",
        })

    findings.sort(key=lambda f: RULE_ORDER.index(f["rule"]))
    if any(f["level"] == "BLOCK" for f in findings):
        verdict = "BLOCK"
    elif findings:
        verdict = "HOLD"
    else:
        verdict = "ALLOW"
    return {"verdict": verdict, "findings": findings, "notes": notes}


CONSEQUENCE = {
    "BLOCK": "Without the gate: this application submits as-is, carrying an "
             "error that ends it before a human ever sees it.",
    "HOLD": "Without the gate: this application submits as-is; the flagged "
            "items were never shown to the user.",
    "ALLOW": "No rule fired. The application is consistent with the record "
             "and the posting, and may submit.",
}


def format_verdict(case_name, case_note, result):
    lines = [f"VERDICT: {result['verdict']}"]
    lines.append(f"Case {case_name}" + (f" — {case_note}" if case_note else ""))
    lines.append("")
    if result["findings"]:
        for f in result["findings"]:
            lines.append(f"  {f['rule']} {f['code']:<22} {f['level']:<5}  {f['reason']}")
    else:
        lines.append("  (no findings)")
    for n in result["notes"]:
        lines.append(f"  note: {n}")
    lines.append("")
    lines.append(CONSEQUENCE[result["verdict"]])
    return "\n".join(lines)
