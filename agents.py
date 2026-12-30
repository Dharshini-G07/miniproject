"""Specialist agents + orchestrator.

Baseline implementation: no cloud calls. Retrieval = TF-IDF (local RAG);
judgement = transparent rules. An OPTIONAL local LLM (Ollama) can add a note to the
explanation if the environment variable OLLAMA_MODEL is set.
"""
import json
import os
import re
import urllib.request

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

MIN_SIM = 0.10   # below this -> no usable policy evidence -> Needs Review
OK_SIM = 0.22    # at/above this and no conflict -> Compliant

CATEGORIES = {
    "Data sharing": ["share", "disclose", "third part", "transfer", "sell", "affiliate"],
    "Data retention": ["retain", "retention", "delete", "erase", "storage", "archive"],
    "Confidentiality": ["confidential", "non-disclosure", "proprietary"],
    "Security": ["encrypt", "security", "breach", "access control", "password", "safeguard"],
    "Termination": ["terminat", "notice", "cancel"],
    "Payment": ["payment", "invoice", "fee", "penalt", "paid", "pay "],
    "Liability": ["liab", "indemn", "damages", "warrant"],
    "Employment": ["employee", "salary", "leave", "recruit", "candidate", "hire", "hiring"],
    "Governing law": ["governing law", "governed by", "jurisdiction", "arbitration"],
}


def classify(text):
    t = text.lower()
    scores = {c: sum(k in t for k in kws) for c, kws in CATEGORIES.items()}
    best = max(scores, key=scores.get)
    return best if scores[best] > 0 else "General"


def obligation_type(text):
    t = text.lower()
    if re.search(r"\b(shall not|must not|may not|cannot|prohibited|not permitted)\b", t):
        return "prohibition"
    if re.search(r"\b(shall|must|will|required to|agrees to)\b", t):
        return "obligation"
    if re.search(r"\b(may|can|entitled|permitted|allowed|reserves the right)\b", t):
        return "permission"
    return "statement"


# ---------------------------------------------------------------- Clause agent
class ClauseAgent:
    @staticmethod
    def run(text):
        return {"category": classify(text), "type": obligation_type(text)}


# ---------------------------------------------------------------- Privacy agent
PII_PATTERNS = {
    "email address": r"[\w.+-]+@[\w-]+\.[\w.-]+",
    "phone number": r"(?<!\d)(?:\+91[\s-]?)?[6-9]\d{9}(?!\d)",
    "Aadhaar-like number": r"\b\d{4}\s\d{4}\s\d{4}\b",
    "PAN number": r"\b[A-Z]{5}\d{4}[A-Z]\b",
    "card-like number": r"\b(?:\d{4}[ -]){3}\d{4}\b",
}
PII_WORDS = ["personal data", "personal information", "employee data", "medical", "health record",
             "biometric", "bank account", "date of birth", "customer data"]


class PrivacyAgent:
    @staticmethod
    def run(text):
        found = [name for name, pat in PII_PATTERNS.items() if re.search(pat, text)]
        mentions = [f"mentions '{w}'" for w in PII_WORDS if w in text.lower()]
        # "pii" = actual personal values inside the clause (escalates to a human);
        # keyword mentions only raise severity, they do not block a Compliant verdict.
        return {"flags": found + mentions, "pii": bool(found), "any": bool(found or mentions)}


# ---------------------------------------------------------------- Bias & Fairness agent
BIAS_PATTERNS = {
    "gender": [r"\bmales? only\b", r"\bfemales? only\b", r"\bmen only\b", r"\bwomen only\b",
               r"\bmale candidates?\b", r"\bfemale candidates?\b", r"\bmanpower\b"],
    "age": [r"\byoung\b", r"\bno older than\b", r"\bfresh graduates? only\b"],
    "marital status": [r"\bunmarried\b", r"\bpregnan"],
    "disability": [r"\bable-bodied\b"],
}


class FairnessAgent:
    @staticmethod
    def run(text):
        t = text.lower()
        flags = []
        for kind, pats in BIAS_PATTERNS.items():
            for p in pats:
                m = re.search(p, t)
                if m:
                    flags.append(f"possible {kind} bias: '{m.group(0)}'")
        return {"flags": flags}


# ---------------------------------------------------------------- Policy index (RAG)
class PolicyIndex:
    def __init__(self, sections):
        self.sections = sections            # list of dicts {heading, text}
        docs = [s["heading"] + " " + s["text"] for s in sections]
        self.vec = TfidfVectorizer(stop_words="english", ngram_range=(1, 2), sublinear_tf=True)
        self.mat = self.vec.fit_transform(docs)

    def top(self, query, category=None):
        sims = cosine_similarity(self.vec.transform([query]), self.mat)[0].copy()
        if category and category != "General":          # prefer a section on the same topic
            for k, sec in enumerate(self.sections):
                if classify(sec["heading"] + " " + sec["text"]) == category:
                    sims[k] += 0.15
        i = int(sims.argmax())
        return i, float(min(sims[i], 1.0))

    @staticmethod
    def best_sentence(section_text, query):
        sents = [s.strip() for s in re.split(r"(?<=[.;])\s+|\n", section_text) if len(s.strip()) > 15]
        if not sents:
            return section_text
        try:
            v = TfidfVectorizer(stop_words="english").fit(sents + [query])
            sims = cosine_similarity(v.transform([query]), v.transform(sents))[0]
            return sents[int(sims.argmax())]
        except ValueError:
            return sents[0]


# ---------------------------------------------------------------- Compliance agent
UNIT_DAYS = {"day": 1, "week": 7, "month": 30, "year": 365}
DUR = r"(\d+)\s*(?:\(\d+\)\s*)?(day|week|month|year)s?"
DUR_RE = re.compile(DUR, re.I)
MAX_RE = re.compile(r"(?:no more than|not more than|at most|maximum of|not exceed(?:ing)?|up to|within)\s+(?:a period of\s+)?" + DUR, re.I)
MIN_RE = re.compile(r"(?:at least|minimum of|no less than|not less than)\s+" + DUR, re.I)
WAIVER_RE = re.compile(r"\b(not required to|no obligation to|need not|waives?|exempt(?:ed)? from|without any obligation)\b", re.I)
SHARE_RE = re.compile(r"\b(share|disclose|transfer|sell|provide)\b", re.I)
CONSENT_RE = re.compile(r"\b(consent|authori[sz]ation|written approval|permission)\b", re.I)


def _days(n, unit):
    return int(n) * UNIT_DAYS[unit.lower()]


def verify_quote(evidence, policy_text):
    norm = lambda s: " ".join(s.split()).lower()
    return norm(evidence) in norm(policy_text)


class ComplianceAgent:
    @staticmethod
    def run(clause_text, clause_info, index, policy_text, ok_sim=OK_SIM):
        i, score = index.top(clause_text, clause_info["category"])
        sec = index.sections[i]
        out = {"section": sec["heading"], "similarity": round(score, 3), "evidence": "",
               "verdict": "Needs Review", "reason": ""}
        if score < MIN_SIM:
            out["reason"] = "No sufficiently relevant policy section was found."
            return out
        ev = PolicyIndex.best_sentence(sec["text"], clause_text)
        out["evidence"] = ev
        if not verify_quote(ev, policy_text):            # evidence must exist in policy
            out["reason"] = "Evidence could not be verified in the policy text."
            return out

        sec_text = sec["text"]
        sec_cat = classify(sec["heading"] + " " + sec_text)
        violations = []

        # 1) numeric limits (only when clause and policy section talk about the same topic)
        if sec_cat == clause_info["category"] or score >= 0.30:
            durs = [_days(n, u) for n, u in DUR_RE.findall(clause_text)]
            maxes = [_days(n, u) for n, u in MAX_RE.findall(sec_text)]
            mins = [_days(n, u) for n, u in MIN_RE.findall(sec_text)]
            for d in durs:
                if maxes and d > min(maxes):
                    violations.append(f"clause allows {d} days but the policy allows at most {min(maxes)} days")
                if mins and d < max(mins):
                    violations.append(f"clause gives {d} days but the policy requires at least {max(mins)} days")

        # 2) sharing / disclosure without the consent the policy requires
        if (re.search(r"\b(shall not|must not|may not)\b[^.]*\b(share|disclose|transfer|sell)", sec_text, re.I)
                and CONSENT_RE.search(sec_text)
                and clause_info["type"] == "permission" and SHARE_RE.search(clause_text)
                and not CONSENT_RE.search(clause_text)
                and "regulator" not in clause_text.lower() and "required by law" not in clause_text.lower()):
            violations.append("clause permits sharing/disclosure without the consent the policy requires")

        # 3) waiver of an obligation that the policy imposes
        if WAIVER_RE.search(clause_text) and re.search(r"\b(shall|must|required)\b", sec_text, re.I):
            violations.append("clause waives an obligation that the policy imposes")

        if violations:
            out["verdict"], out["reason"] = "Non-Compliant", "; ".join(violations) + "."
        elif score >= ok_sim:
            out["verdict"], out["reason"] = "Compliant", "Clause is consistent with the matched policy section."
        else:
            out["reason"] = "Weak match with the policy; evidence is not strong enough to decide."
        return out


# ---------------------------------------------------------------- Explanation agent
SEV_ORDER = ["None", "Low", "Medium", "High"]


def _llm_note(prompt):
    model = os.environ.get("OLLAMA_MODEL")
    if not model:
        return ""
    try:
        req = urllib.request.Request(
            os.environ.get("OLLAMA_URL", "http://localhost:11434/api/generate"),
            data=json.dumps({"model": model, "prompt": prompt, "stream": False}).encode(),
            headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read())["response"].strip()[:400]
    except Exception:
        return ""


class ExplanationAgent:
    @staticmethod
    def run(clause_text, info, priv, fair, comp, conflicts):
        v = comp["verdict"]
        if v == "Non-Compliant":
            sev = "High" if (priv["any"] or info["category"] in ("Data sharing", "Security", "Data retention")) else "Medium"
        elif v == "Needs Review":
            sev = "Medium" if (priv["any"] or fair["flags"]) else "Low"
        else:
            sev = "None"
        if fair["flags"] and SEV_ORDER.index(sev) < 2:
            sev = "Medium"
        parts = [f"Category: {info['category']} ({info['type']})."]
        if comp["reason"]:
            parts.append(comp["reason"])
        if priv["flags"]:
            parts.append("Privacy Agent: " + ", ".join(priv["flags"]) + ".")
        if fair["flags"]:
            parts.append("Fairness Agent: " + "; ".join(fair["flags"]) + ".")
        if conflicts:
            parts.append("Orchestrator: " + " ".join(conflicts))
        note = _llm_note(f"In two sentences explain whether this clause conflicts with the policy.\n"
                         f"Clause: {clause_text}\nPolicy evidence: {comp['evidence']}")
        if note:
            parts.append("Local LLM note: " + note)
        return {"severity": sev, "justification": " ".join(parts)}


# ---------------------------------------------------------------- Orchestrator
def audit(clauses, sections, policy_text, policy_label):
    """clauses: [{no,text,ref}]; sections: [{heading,text}] -> list of result dicts."""
    index = PolicyIndex(sections)
    results = []
    for c in clauses:
        info = ClauseAgent.run(c["text"])
        priv = PrivacyAgent.run(c["text"])
        fair = FairnessAgent.run(c["text"])
        comp = ComplianceAgent.run(c["text"], info, index, policy_text)
        conflicts = []
        if comp["verdict"] == "Compliant":                 # cross-check; re-run stricter
            if priv["pii"] or fair["flags"]:
                comp2 = ComplianceAgent.run(c["text"], info, index, policy_text, ok_sim=OK_SIM + 0.15)
                if comp2["verdict"] != "Compliant" or priv["pii"] or fair["flags"]:
                    conflicts.append("Compliance judged the clause Compliant but another agent raised a "
                                     "privacy/fairness flag; escalated to a human.")
                    comp["verdict"] = "Needs Review"
        ex = ExplanationAgent.run(c["text"], info, priv, fair, comp, conflicts)
        results.append({
            "no": c["no"], "ref": c["ref"], "text": c["text"], "category": info["category"],
            "verdict": comp["verdict"], "severity": ex["severity"], "justification": ex["justification"],
            "evidence": comp["evidence"],
            "evidence_ref": f"{policy_label} | {comp['section']}" if comp["evidence"] else "",
            "similarity": comp["similarity"], "privacy": priv["flags"], "fairness": fair["flags"],
            "conflicts": conflicts,
        })
    return results
