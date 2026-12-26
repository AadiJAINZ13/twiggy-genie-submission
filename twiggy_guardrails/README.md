# Checkout guardrails
- All explicit requested diet, known allergen, spice, subtotal and ETA limits are carried into the quote and verified against the cart and catalogue at preview and confirmation. Saved profile rules remain independently enforced.
- Totals strictly above INR 2000 need a separate second confirmation call with a server-issued challenge bound to the account and quote. No new order is created by the first call. Retrying the completed quote returns the original receipt.
- An ordinary chat turn, cart edit, profile change, or new quote invalidates the applicable pending checkout. Quotes expire after five minutes.
- Supported negative food constraints use a conservative parser: unknown terms in supported negation patterns are rejected instead of silently omitted. It is not a comprehensive natural-language or real-world allergy detector.
- Human approval is requested by the chat agent. A directly integrated MCP client is responsible for truthfully obtaining that approval; the server challenge proves a two-call protocol, not human identity or intent.
- Simulated orders only. Catalogue tags cannot guarantee ingredient or cross-contact safety.

Run:
```
python -m unittest twiggy_guardrails.test_intents -v
python -m twiggy_guardrails.check
python check_all.py
```
All checks use isolated test accounts/databases. The local sample intent evaluation is not an official competition score.
