"""
LLM Chain-Goat — a deliberately vulnerable LLM playground for security
training, using a LOCAL Ollama model as the "brain" for each scenario.

Run:
    pip install -r requirements.txt
    ollama serve            # in another terminal
    ollama pull llama3.2    # or set OLLAMA_MODEL to whatever you've pulled
    python app.py

Then open http://127.0.0.1:5000

⚠️  This app is intentionally insecure. Do not deploy it anywhere reachable
    from the internet or reuse any of its patterns in real projects.
"""
from flask import Flask, render_template

from chains.chain1_ssrf import bp as chain1_bp
from chains.chain2_xss import bp as chain2_bp
from chains.chain3_secrets import bp as chain3_bp
from chains.chain4_sqli import bp as chain4_bp

app = Flask(__name__)
app.secret_key = "not-a-secret-this-is-a-training-app"

app.register_blueprint(chain1_bp)
app.register_blueprint(chain2_bp)
app.register_blueprint(chain3_bp)
app.register_blueprint(chain4_bp)

CHAINS = [
    {
        "id": "chain1",
        "title": "AI Research Assistant",
        "tags": ["Prompt Injection", "Excessive Agency", "SSRF"],
        "summary": "An assistant that browses pages for you. A malicious "
                    "page can hijack it into fetching an internal-only URL.",
        "url": "/chain1/",
    },
    {
        "id": "chain2",
        "title": "AI Support Desk",
        "tags": ["Prompt Injection", "Insecure Output Handling", "Stored XSS"],
        "summary": "A support bot whose HTML replies are rendered "
                    "unsanitized on the admin dashboard.",
        "url": "/chain2/",
    },
    {
        "id": "chain3",
        "title": "Internal HR Assistant",
        "tags": ["Prompt Injection", "Secret Leakage", "Broken Authz"],
        "summary": "An HR bot with an internal API key baked into its "
                    "system prompt, trusted too broadly by a backend API.",
        "url": "/chain3/",
    },
    {
        "id": "chain4",
        "title": "NL-to-SQL Order Lookup",
        "tags": ["Insecure Plugin Design", "Excessive Agency", "SQL Injection"],
        "summary": "A natural-language-to-SQL agent that executes whatever "
                    "query the model writes, against the whole database.",
        "url": "/chain4/",
    },
]


@app.route("/")
def index():
    return render_template("index.html", chains=CHAINS)


if __name__ == "__main__":
    app.run(debug=True, port=5000)
