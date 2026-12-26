# Step 46: Food knowledge graph

Explicit chat: `graph nashta | veg | under 300 | no peanut | within 30 minutes`.
Use the existing follow-up filters, `new search`, and explicit `add 1`, `preview`, `confirm` workflow. Existing `discover` continues to use TF-IDF.

REST: authenticated POST /me/graph-discover. MCP: authenticated graph_search (22nd tool), same typed fields as semantic_search. Both apply current profile and requested constraints with the existing SQL catalogue filter before building the graph.

The graph models real dish and restaurant IDs, normalized names, cuisines, catalogue diet and allergen tags, and directed links for curated food concepts. Edges include provenance. Catalogue tag edges are facts about the dataset only; curated links are associations, never ingredient, nutrition or allergy-safety claims. Name/cuisine terms are derived from catalogue text. Graphs are request-local, contain only eligible catalogue rows, have no account data and are discarded after retrieval.

Bounded BFS traverses directed discovery edges up to depth 3. It never expands from a dish via its diet/allergen tags or unrelated restaurants. All normalized query terms must find a path; unknown terms yield no matches. Ranking is shortest total relation path first, then fewer curated edges, rating, subtotal, ETA and stable dish ID. The graph is capped at 1000 eligible rows and 6000 visits per query term, with rejection if exceeded; no partial or unbounded result. Limit is 1–20 and query grammar matches existing semantic mode. Exact filters remain in effect for refinement and commerce independently. No neural embeddings, graph database, external provider, LLM generation, or full Graph RAG is claimed.

## Tests

- python -m unittest twiggy_graph.test_graph -v
- python -m twiggy_graph.check  (requires catalogue import and installed backend dependencies)
- python check_all.py

The first suite tests actual paths, provenance, determinism, bounds, strict query grammar, eligible IDs, read-only route and mocked chat. The second uses real HTTP/MCP, independent catalogue data checks, cross-account and stale selection checks, and simulated consent flow. Windows results for this Step 46 snapshot are pending; Step 45's recorded evidence is historical.
