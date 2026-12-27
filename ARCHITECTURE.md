# Architecture
Browser -> /chat (SSE) -> Genie -> /mcp (same tools as external clients) -> core.py -> SQLite
- Confirmation id is stored server-side: per user, single use, 5 minutes, tied to the cart contents. A prompt cannot forge it.
- It does not prove a human agreed: an external MCP client could preview and place in one turn. Genie closes this by hiding place_order from the model and placing only on a user "yes".
- Allergen and diet checks run at add, preview and place; missing allergen data is refused.
- Restaurant descriptions are never returned to models. Names are truncated, not otherwise sanitised.
- Ask versus act is decided by the system prompt.
- Order status is computed from elapsed time (SIM_STEP seconds per stage).
