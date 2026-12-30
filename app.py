"""Privacy-First Multi-Agent AI Document Auditor - Flask web app.
Run:  python app.py   ->  http://127.0.0.1:5000
"""
import csv
import datetime as dt
import io
import json
import os
import uuid
from functools import wraps

from cryptography.fernet import Fernet
from flask import (Flask, Response, abort, flash, g, redirect, render_template,
                   request, session, url_for)
from werkzeug.security import check_password_hash

import agents
import db
import docparse

BASE = os.path.dirname(os.path.abspath(__file__))
INST = os.path.join(BASE, "instance")
TMP = os.path.join(INST, "tmp_uploads")
os.makedirs(TMP, exist_ok=True)


def _key(name, make):
    p = os.path.join(INST, name)
    if not os.path.exists(p):
        with open(p, "wb") as f:
            f.write(make())
    with open(p, "rb") as f:
        return f.read()


app = Flask(__name__)
app.secret_key = _key("flask.key", lambda: os.urandom(32).hex().encode())
app.config["MAX_CONTENT_LENGTH"] = 10 * 1024 * 1024
FERNET = Fernet(_key("data.key", Fernet.generate_key))   # encrypts stored clause text
app.teardown_appcontext(db.close_db)
db.init_db()


# ------------------------------------------------------------------ helpers
def now():
    return dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def log(action, ref=""):
    """Audit log keeps references and actions only - never clause text."""
    db.get_db().execute("INSERT INTO logs(ts,username,action,ref) VALUES(?,?,?,?)",
                        (now(), session.get("username", "-"), action, ref))
    db.get_db().commit()


def login_required(*roles):
    def deco(fn):
        @wraps(fn)
        def wrap(*a, **k):
            if "uid" not in session:
                return redirect(url_for("login"))
            if roles and session["role"] not in roles:
                abort(403)
            return fn(*a, **k)
        return wrap
    return deco


@app.context_processor
def inject():
    return {"user": session.get("username"), "role": session.get("role")}


def policy_label(p):
    return f"{p['code']} v{p['version']} (effective {p['effective_date']})"


def run_audit(filename, user_id, policy, clauses, parent_id=None):
    d = db.get_db()
    secs = [dict(r) for r in d.execute("SELECT heading,text FROM policy_sections WHERE policy_id=?", (policy["id"],))]
    results = agents.audit(clauses, secs, policy["text"], policy_label(policy))
    cur = d.execute("INSERT INTO audits(filename,user_id,policy_id,parent_id,created_at) VALUES(?,?,?,?,?)",
                    (filename, user_id, policy["id"], parent_id, now()))
    aid = cur.lastrowid
    for r in results:
        d.execute("""INSERT INTO results(audit_id,clause_no,ref,clause_enc,category,verdict,severity,justification,
                     evidence,evidence_ref,similarity,privacy,fairness,conflicts,final_verdict)
                     VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                   (aid, r["no"], r["ref"], FERNET.encrypt(r["text"].encode()), r["category"], r["verdict"],
                    r["severity"], r["justification"], r["evidence"], r["evidence_ref"], r["similarity"],
                    json.dumps(r["privacy"]), json.dumps(r["fairness"]), json.dumps(r["conflicts"]), r["verdict"]))
    d.commit()
    return aid


def own_audit_or_404(aid):
    a = db.get_db().execute("SELECT * FROM audits WHERE id=?", (aid,)).fetchone()
    if not a:
        abort(404)
    if a["user_id"] != session["uid"]:          # users only view audits allocated to them
        abort(403)
    return a


# ------------------------------------------------------------------ auth
@app.route("/")
def index():
    return redirect(url_for("dashboard" if "uid" in session else "login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        u = db.get_db().execute("SELECT * FROM users WHERE username=?", (request.form["username"].strip(),)).fetchone()
        if u and check_password_hash(u["pw_hash"], request.form["password"]):
            session.clear()
            session.update(uid=u["id"], username=u["username"], role=u["role"])
            log("login")
            return redirect(url_for("dashboard"))
        flash("Invalid username or password.", "err")
    return render_template("login.html")


@app.route("/logout")
def logout():
    log("logout")
    session.clear()
    return redirect(url_for("login"))


# ------------------------------------------------------------------ dashboard
@app.route("/dashboard")
@login_required()
def dashboard():
    d = db.get_db()
    if session["role"] == "reviewer":
        rows = d.execute("""SELECT a.*, p.code, p.version, p.status pstatus FROM audits a JOIN policies p ON p.id=a.policy_id
                            WHERE a.user_id=? ORDER BY a.id DESC""", (session["uid"],)).fetchall()
    else:  # owner / officer see metadata only (no clause text)
        rows = d.execute("""SELECT a.*, p.code, p.version, p.status pstatus, u.username uname FROM audits a
                            JOIN policies p ON p.id=a.policy_id JOIN users u ON u.id=a.user_id
                            ORDER BY a.id DESC""").fetchall()
    stats = {}
    for a in rows:
        c = d.execute("SELECT final_verdict v, COUNT(*) n FROM results WHERE audit_id=? GROUP BY final_verdict", (a["id"],)).fetchall()
        stats[a["id"]] = {r["v"]: r["n"] for r in c}
    return render_template("dashboard.html", audits=rows, stats=stats)


# ------------------------------------------------------------------ policies
@app.route("/policies")
@login_required()
def policies():
    d = db.get_db()
    q = "SELECT * FROM policies ORDER BY code, id DESC" if session["role"] != "reviewer" else \
        "SELECT * FROM policies WHERE status='operational' ORDER BY code"
    return render_template("policies.html", rows=d.execute(q).fetchall())


@app.route("/policies/new", methods=["GET", "POST"])
@login_required("owner")
def policy_new():
    if request.method == "POST":
        text = request.form.get("text", "").strip()
        f = request.files.get("file")
        if f and f.filename:
            text = f.read().decode("utf-8", errors="ignore")
        code, ver = request.form["code"].strip(), request.form["version"].strip()
        if not (text and code and ver):
            flash("Policy ID, version and text are required.", "err")
            return render_template("policy_new.html")
        d = db.get_db()
        cur = d.execute("""INSERT INTO policies(code,version,effective_date,source,status,text,created_by,created_at)
                           VALUES(?,?,?,?,?,?,?,?)""",
                        (code, ver, request.form["effective_date"], request.form["source"].strip(),
                         "submitted", text, session["username"], now()))
        for h, b in docparse.split_policy_sections(text):
            d.execute("INSERT INTO policy_sections(policy_id,heading,text) VALUES(?,?,?)", (cur.lastrowid, h, b))
        d.commit()
        log("policy submitted", f"{code} v{ver}")
        flash("Policy submitted. Next: validate, then owner and compliance officer must both approve.", "ok")
        return redirect(url_for("policies"))
    return render_template("policy_new.html")


@app.route("/policies/<int:pid>/<action>", methods=["POST"])
@login_required("owner", "officer")
def policy_action(pid, action):
    d = db.get_db()
    p = d.execute("SELECT * FROM policies WHERE id=?", (pid,)).fetchone() or abort(404)
    if action == "validate" and p["status"] == "submitted":
        n = d.execute("SELECT COUNT(*) FROM policy_sections WHERE policy_id=?", (pid,)).fetchone()[0]
        if n == 0 or not p["effective_date"]:
            flash("Validation failed: no sections found or no effective date.", "err")
        else:
            d.execute("UPDATE policies SET status='validated' WHERE id=?", (pid,))
            flash(f"Validated ({n} sections indexed).", "ok")
    elif action == "approve" and p["status"] == "validated":
        col = "owner_ok" if session["role"] == "owner" else "officer_ok"
        d.execute(f"UPDATE policies SET {col}=1 WHERE id=?", (pid,))
        p = d.execute("SELECT * FROM policies WHERE id=?", (pid,)).fetchone()
        if p["owner_ok"] and p["officer_ok"]:
            d.execute("UPDATE policies SET status='superseded' WHERE code=? AND status='operational'", (p["code"],))
            d.execute("UPDATE policies SET status='operational' WHERE id=?", (pid,))
            flash("Both approvals received: policy is now OPERATIONAL. Older versions are superseded.", "ok")
        else:
            flash("Approval recorded. Waiting for the other approver.", "ok")
    else:
        flash("Action not allowed in the current status.", "err")
    d.commit()
    log(f"policy {action}", f"{p['code']} v{p['version']}")
    return redirect(url_for("policies"))


# ------------------------------------------------------------------ upload & audit
@app.route("/upload", methods=["GET", "POST"])
@login_required("reviewer")
def upload():
    d = db.get_db()
    pols = d.execute("SELECT * FROM policies WHERE status='operational' ORDER BY code").fetchall()
    if request.method == "POST":
        f = request.files.get("document")
        ext = os.path.splitext(f.filename or "")[1].lower()
        pol = d.execute("SELECT * FROM policies WHERE id=? AND status='operational'",
                        (request.form.get("policy_id", 0),)).fetchone()
        if not f or ext not in (".txt", ".pdf", ".docx") or not pol:
            flash("Choose a .txt, .pdf or .docx file and an operational policy.", "err")
            return render_template("upload.html", pols=pols)
        tmp = os.path.join(TMP, uuid.uuid4().hex + ext)
        f.save(tmp)
        try:
            pages = docparse.read_pages(tmp, ext)
        except Exception as e:
            flash(f"Could not read the file: {e}", "err")
            return render_template("upload.html", pols=pols)
        finally:
            os.remove(tmp)                       # original file never kept
        clauses = docparse.split_clauses(pages, f.filename)
        if not clauses:
            flash("No clauses found (scanned PDF? OCR is not included in this baseline).", "err")
            return render_template("upload.html", pols=pols)
        aid = run_audit(f.filename, session["uid"], pol, clauses)
        log("audit created", f"audit#{aid} policy {pol['code']} v{pol['version']}")
        return redirect(url_for("audit_view", aid=aid))
    return render_template("upload.html", pols=pols)


@app.route("/audit/<int:aid>")
@login_required("reviewer")
def audit_view(aid):
    a = own_audit_or_404(aid)
    d = db.get_db()
    pol = d.execute("SELECT * FROM policies WHERE id=?", (a["policy_id"],)).fetchone()
    rows = d.execute("SELECT * FROM results WHERE audit_id=? ORDER BY clause_no", (aid,)).fetchall()
    items = []
    for r in rows:
        x = dict(r)
        x["clause"] = FERNET.decrypt(r["clause_enc"]).decode() if r["clause_enc"] else "[erased]"
        for k in ("privacy", "fairness", "conflicts"):
            x[k] = json.loads(r[k] or "[]")
        items.append(x)
    flt = request.args.get("v")
    if flt:
        items = [i for i in items if i["final_verdict"] == flt]
    return render_template("audit.html", a=a, pol=pol, items=items, label=policy_label(pol), flt=flt)


@app.route("/audit/<int:aid>/review/<int:rid>", methods=["POST"])
@login_required("reviewer")
def review(aid, rid):
    own_audit_or_404(aid)
    act = request.form["action"]
    if act not in ("approved", "rejected", "edited"):
        abort(400)
    d = db.get_db()
    r = d.execute("SELECT * FROM results WHERE id=? AND audit_id=?", (rid, aid)).fetchone() or abort(404)
    final = request.form.get("new_verdict") if act == "edited" else r["final_verdict"]
    if final not in ("Compliant", "Non-Compliant", "Needs Review"):
        abort(400)
    d.execute("UPDATE results SET reviewer_action=?, reviewer_note=?, final_verdict=? WHERE id=?",
              (act, request.form.get("note", "").strip(), final, rid))
    d.commit()
    log(f"clause {act}", f"audit#{aid} clause#{r['clause_no']}")      # reference only
    return redirect(url_for("audit_view", aid=aid) + f"#c{r['clause_no']}")


@app.route("/audit/<int:aid>/export")
@login_required("reviewer")
def export(aid):
    own_audit_or_404(aid)
    rows = db.get_db().execute("SELECT * FROM results WHERE audit_id=? ORDER BY clause_no", (aid,)).fetchall()
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["clause_no", "reference", "category", "verdict", "severity", "justification",
                "policy_evidence", "policy_reference", "reviewer_action", "reviewer_note", "final_verdict"])
    for r in rows:     # clause text is NOT exported
        w.writerow([r["clause_no"], r["ref"], r["category"], r["verdict"], r["severity"], r["justification"],
                    r["evidence"], r["evidence_ref"], r["reviewer_action"], r["reviewer_note"], r["final_verdict"]])
    log("export", f"audit#{aid}")
    return Response(out.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": f"attachment; filename=audit_{aid}.csv"})


@app.route("/audit/<int:aid>/erase", methods=["POST"])
@login_required("reviewer")
def erase(aid):
    own_audit_or_404(aid)
    db.get_db().execute("UPDATE results SET clause_enc=NULL WHERE audit_id=?", (aid,))
    db.get_db().commit()
    log("clause text erased", f"audit#{aid}")
    flash("Stored clause text erased. Findings and references are kept; re-audit is no longer possible.", "ok")
    return redirect(url_for("audit_view", aid=aid))


@app.route("/audit/<int:aid>/reaudit", methods=["POST"])
@login_required("owner", "officer")
def reaudit(aid):
    """Re-audit is never automatic: an owner/officer must authorise it."""
    d = db.get_db()
    a = d.execute("SELECT * FROM audits WHERE id=?", (aid,)).fetchone() or abort(404)
    old = d.execute("SELECT * FROM policies WHERE id=?", (a["policy_id"],)).fetchone()
    new = d.execute("SELECT * FROM policies WHERE code=? AND status='operational'", (old["code"],)).fetchone()
    rows = d.execute("SELECT clause_no,ref,clause_enc FROM results WHERE audit_id=? ORDER BY clause_no", (aid,)).fetchall()
    if not new or new["id"] == old["id"]:
        flash("No newer operational version of this policy.", "err")
    elif any(r["clause_enc"] is None for r in rows):
        flash("Clause text was erased; cannot re-audit.", "err")
    else:
        clauses = [{"no": r["clause_no"], "ref": r["ref"], "text": FERNET.decrypt(r["clause_enc"]).decode()} for r in rows]
        nid = run_audit(a["filename"], a["user_id"], new, clauses, parent_id=aid)
        log("re-audit authorised", f"audit#{aid} -> audit#{nid} policy {new['code']} v{new['version']}")
        flash(f"Re-audit created as audit #{nid} under {policy_label(new)}.", "ok")
    return redirect(url_for("dashboard"))


@app.route("/logs")
@login_required("owner", "officer")
def logs():
    rows = db.get_db().execute("SELECT * FROM logs ORDER BY id DESC LIMIT 300").fetchall()
    return render_template("logs.html", rows=rows)


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
