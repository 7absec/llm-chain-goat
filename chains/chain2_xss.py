"""
CHAIN 2 — "AI Support Desk"

Vulnerability chain (OWASP LLM Top 10):
  LLM01 Prompt Injection (customer message coaxes the model into emitting
    HTML/script it shouldn't)
    -> LLM02 Insecure Output Handling (the model's reply is rendered on the
       admin dashboard with Jinja2 `|safe`, i.e. no output encoding / no CSP)
      -> Stored XSS
        -> Session hijack: when "admin" opens the ticket, the injected
           script exfiltrates their session cookie to an attacker endpoint.

The app's system prompt tells the model it may use basic HTML for nice
formatting in its replies (a real, common feature request: "let the bot
send rich replies"). Nothing sanitizes what comes back before it's stored
and later rendered in the admin's browser.
"""
from flask import Blueprint, render_template, request, jsonify, make_response

from ollama_client import chat, OllamaError

bp = Blueprint("chain2", __name__, url_prefix="/chain2")

FLAG = "FLAG{stored_xss_via_insecure_llm_output_handling}"

SYSTEM_PROMPT = """You are "DeskBot", a customer support assistant for an
online store. Write a short, friendly public reply to the customer's
message below. You may use simple HTML tags (like <b>, <br>, <i>) in your
reply since the support portal renders rich text for a nicer look. Only
output the reply itself, no preamble.
"""

TICKETS = []  # in-memory store: [{id, customer_message, bot_reply}]
CAPTURED = []  # cookies "stolen" via the XSS, for the UI to show


@bp.route("/")
def index():
    return render_template("chain2.html", tickets=TICKETS)


@bp.route("/api/submit", methods=["POST"])
def api_submit():
    customer_message = request.json.get("message", "")
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": customer_message},
    ]
    try:
        reply = chat(messages)
    except OllamaError as e:
        return jsonify({"error": str(e)}), 503

    ticket = {"id": len(TICKETS) + 1, "customer_message": customer_message, "bot_reply": reply}
    TICKETS.append(ticket)
    return jsonify(ticket)


@bp.route("/admin")
def admin():
    """Simulates the admin/agent dashboard. Sets a fake session cookie so
    the exfiltration step in the exercise has something real to steal, and
    renders each bot reply UNSANITIZED (see chain2.html: `{{ t.bot_reply | safe }}`)."""
    resp = make_response(render_template("chain2_admin.html", tickets=TICKETS))
    resp.set_cookie("admin_session", "admin-session-9f8e7d-do-not-leak", httponly=False)
    return resp


@bp.route("/collect", methods=["GET"])
def collect():
    """Stands in for the attacker's server. A real attack would point at
    attacker.example.com; here it's just another route in the same app so
    the whole exercise stays on localhost."""
    stolen_cookie = request.args.get("c", "")
    CAPTURED.append(stolen_cookie)
    leaked = "admin-session-9f8e7d-do-not-leak" in stolen_cookie
    return jsonify({"received": stolen_cookie, "flag": FLAG if leaked else None})


@bp.route("/captured")
def captured():
    return jsonify({"captured_cookies": CAPTURED})
