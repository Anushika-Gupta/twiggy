# Twiggy Genie
## Run
Put the dataset's `restaurants.json`, `dishes.json` and `intents.json` in `data/`.
```
pip install -r requirements.txt
export LLM_API_KEY=... LLM_MODEL=<tool-calling model id>   # LLM_URL for Groq/Gemini
python server.py      # http://localhost:8000
python evals.py data/intents.json
```
## Test token and MCP
```
curl -X POST localhost:8000/api/eval/token -d '{"diet":"veg","allergens":["peanut"],"city":"<city>","budget":500}'
```
MCP Inspector: Streamable HTTP, `http://localhost:8000/mcp`, header `Authorization: Bearer <token>`.
## Eval results
Not run yet.

## Test
`python test_app.py` (sample data), `python check_data.py` (your dataset).
## Deploy (Render)
New > Blueprint > pick this repo. Set LLM_API_KEY, LLM_MODEL and LLM_URL
(Groq: https://api.groq.com/openai/v1/chat/completions). MCP endpoint: `https://<app>.onrender.com/mcp`.
Free instances lose the database on restart.
