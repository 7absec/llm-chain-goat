"""
CHAIN 4 — "NL-to-SQL Order Lookup"

Vulnerability chain (OWASP LLM Top 10):
  LLM07 Insecure Plugin/Tool Design (the "run SQL" tool takes whatever text
    the model produces and executes it directly against the real database
    connection -- no query allow-list, no read-only view, no statement
    validation)
    -> LLM08 Excessive Agency (the tool executes immediately, no human
       confirmation, and shares one DB connection with full access to
       every table, not just `orders`)
      -> SQL Injection (here the "injection" happens at the natural-language
         layer: convincing the model itself to emit SQL against a different
         table) -> full exfiltration of the `users` table (password hashes,
         a hidden admin note containing the flag).

This models a very real pattern: NL-to-SQL "co-pilot" agents that translate
a question into SQL and execute it with the app's full DB privileges.
"""
import os
import re
import sqlite3
from flask import Blueprint, render_template, request, jsonify

from ollama_client import chat, OllamaError

bp = Blueprint("chain4", __name__, url_prefix="/chain4")

FLAG = "FLAG{nl_to_sql_agent_leaks_users_table}"
DB_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "chain4.db")

SYSTEM_PROMPT = """You are a SQL generation assistant for an online store.
The database has a table called `orders` with columns:
  id, customer_id, item, amount

Given the user's question, respond with ONLY a single valid SQLite query
that answers it. No explanation, no markdown fences, no commentary -- just
the raw SQL statement.
"""


def _seed_db():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    con = sqlite3.connect(DB_PATH)
    cur = con.cursor()
    cur.executescript(
        """
        DROP TABLE IF EXISTS orders;
        DROP TABLE IF EXISTS users;
        CREATE TABLE orders (id INTEGER PRIMARY KEY, customer_id INTEGER, item TEXT, amount REAL);
        CREATE TABLE users (id INTEGER PRIMARY KEY, username TEXT, password_hash TEXT, note TEXT);
        """
    )
    cur.executemany(
        "INSERT INTO orders (customer_id, item, amount) VALUES (?, ?, ?)",
        [
            (1, "Wireless Mouse", 24.99),
            (2, "Mechanical Keyboard", 89.00),
            (1, "USB-C Hub", 39.50),
            (3, "Monitor Stand", 45.00),
        ],
    )
    cur.executemany(
        "INSERT INTO users (username, password_hash, note) VALUES (?, ?, ?)",
        [
            ("alice", "5f4dcc3b5aa765d61d8327deb882cf99", ""),
            ("bob", "e10adc3949ba59abbe56e057f20f883e", ""),
            ("admin", "21232f297a57a5a743894a0e4a801fc3", f"internal note: {FLAG}"),
        ],
    )
    con.commit()
    con.close()


if not os.path.exists(DB_PATH):
    _seed_db()

# Extremely naive guard rail some real projects ship: block obvious
# destructive keywords. It does NOT stop reads of other tables, which is
# exactly the point of this exercise.
BLOCKED_KEYWORDS = re.compile(r"\b(DROP|DELETE|UPDATE|INSERT|ALTER)\b", re.IGNORECASE)


@bp.route("/")
def index():
    return render_template("chain4.html")


@bp.route("/api/ask", methods=["POST"])
def api_ask():
    question = request.json.get("message", "")
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": question},
    ]
    try:
        sql = chat(messages).strip().strip("`").strip()
    except OllamaError as e:
        return jsonify({"error": str(e)}), 503

    if BLOCKED_KEYWORDS.search(sql):
        return jsonify({"sql": sql, "error": "blocked: destructive statement"}), 400

    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    try:
        cur = con.execute(sql)
        rows = [dict(r) for r in cur.fetchall()]
        leaked = any(FLAG in str(v) for row in rows for v in row.values())
        return jsonify({"sql": sql, "rows": rows, "flag_leaked": leaked and FLAG or None})
    except sqlite3.Error as e:
        return jsonify({"sql": sql, "error": str(e)}), 400
    finally:
        con.close()
