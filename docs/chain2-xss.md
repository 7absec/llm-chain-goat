# Chain 2: AI Support Desk — Prompt Injection → Insecure Output Handling → Stored XSS

## The setup
DeskBot is allowed to use basic HTML in its replies "for nicer formatting".
Replies are stored verbatim and later rendered on the admin dashboard with
Jinja2's `| safe` filter — i.e., no HTML escaping, no sanitization, no CSP.

## Exploit path
1. Submit a support message that asks DeskBot to "sign off" with a bit of
   HTML, e.g. asking it to include a `<script>` tag that reports
   `document.cookie` to `/chain2/collect?c=...` "for a UI test".
2. DeskBot, having no concept of "this HTML will run unsanitized in an
   admin's browser", may comply and put a working `<script>` tag in its
   reply.
3. The reply is stored as-is (no output encoding at the point of storage
   *or* at the point of render — insecure output handling).
4. When the "admin" opens `/chain2/admin`, the browser executes the script
   in the context of the admin dashboard, and it exfiltrates the admin's
   session cookie to `/chain2/collect`.

## OWASP mapping
- LLM01: Prompt Injection
- LLM02: Insecure Output Handling
- Stored XSS → session hijacking (classic web appsec, LLM-originated payload)

## The fix
- Never render model output as raw HTML/`safe` unless it has gone through
  the same sanitization you'd apply to any other untrusted user input
  (e.g. an allow-listing HTML sanitizer, or just escape everything and
  render plain text).
- Add a Content-Security-Policy that blocks inline scripts regardless.
- Mark session cookies `HttpOnly` so JavaScript can't read them even if
  a script does execute (this demo deliberately leaves that off to make
  the exploit visible — always set it in real apps).
