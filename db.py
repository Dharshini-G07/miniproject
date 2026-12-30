"""SQLite helpers + schema + demo users."""
import os
import sqlite3
from flask import g
from werkzeug.security import generate_password_hash

BASE = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE, "instance", "auditor.db")

SCHEMA = """
CREATE TABLE IF NOT EXISTS users(
  id INTEGER PRIMARY KEY, username TEXT UNIQUE, pw_hash TEXT, role TEXT);
CREATE TABLE IF NOT EXISTS policies(
  id INTEGER PRIMARY KEY, code TEXT, version TEXT, effective_date TEXT, source TEXT,
  status TEXT, text TEXT, owner_ok INTEGER DEFAULT 0, officer_ok INTEGER DEFAULT 0,
  created_by TEXT, created_at TEXT);
CREATE TABLE IF NOT EXISTS policy_sections(
  id INTEGER PRIMARY KEY, policy_id INTEGER, heading TEXT, text TEXT);
CREATE TABLE IF NOT EXISTS audits(
  id INTEGER PRIMARY KEY, filename TEXT, user_id INTEGER, policy_id INTEGER,
  parent_id INTEGER, created_at TEXT);
CREATE TABLE IF NOT EXISTS results(
  id INTEGER PRIMARY KEY, audit_id INTEGER, clause_no INTEGER, ref TEXT, clause_enc BLOB,
  category TEXT, verdict TEXT, severity TEXT, justification TEXT, evidence TEXT,
  evidence_ref TEXT, similarity REAL, privacy TEXT, fairness TEXT, conflicts TEXT,
  reviewer_action TEXT DEFAULT 'pending', reviewer_note TEXT, final_verdict TEXT);
CREATE TABLE IF NOT EXISTS logs(
  id INTEGER PRIMARY KEY, ts TEXT, username TEXT, action TEXT, ref TEXT);
"""

DEMO_USERS = [
    ("owner", os.getenv("AUDITOR_OWNER_PASSWORD", ""), "owner"),
    ("officer", os.getenv("AUDITOR_OFFICER_PASSWORD", ""), "officer"),
    ("reviewer", os.getenv("AUDITOR_REVIEWER_PASSWORD", ""), "reviewer"),
]


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
    return g.db


def close_db(_=None):
    d = g.pop("db", None)
    if d is not None:
        d.close()


def init_db():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    con = sqlite3.connect(DB_PATH)
    con.executescript(SCHEMA)
    for u, p, r in DEMO_USERS:
        if not p:
            continue
        if not con.execute("SELECT 1 FROM users WHERE username=?", (u,)).fetchone():
            con.execute("INSERT INTO users(username,pw_hash,role) VALUES(?,?,?)",
                        (u, generate_password_hash(p), r))
    con.commit()
    con.close()
