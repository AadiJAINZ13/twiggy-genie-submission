# Step 25 — Hybrid food concept discovery

## Demo

Use `discover nashta | veg | under 300 | no peanut | within 30 minutes`.
All explicit restrictions must be in clauses after the food concept. Example:
`discover crispy south indian | jain | up to 350 | no dairy`. Results depend
on the real eligible catalogue. "Crispy" and "breakfast" are retrieval
associations, not a promise about preparation, texture, dietary safety or
nutritional suitability. Supported aliases are curated, including nashta,
nasta, meetha and mithai. Unknown query terms with no candidate coverage return
no results. Unknown/unsupported constraint clauses fail closed.

Refine the search with supported edits such as `no dairy, within 25 minutes`.
Use `new search` to switch discovery concepts. Choose an available dish with
`add 1`, then `preview` and explicit `confirm`. The existing order flow
remains simulated. Ordinary saved-search memory supports literal searches
only; a discovery template is explicitly not saved.

## Algorithm

1. Authenticated commerce service obtains the current profile.
2. Merge prompt and account constraints using the existing profile policy.
3. Select only open restaurants in the current city. Apply diet, allergen,
   spice, literal query/cuisine/restaurant filters, quantity-adjusted budget
   and ETA using the existing catalogue filtering.
4. Tokenize only trusted name and cuisine fields; add curated concept terms.
   No description or instructions embedded in descriptions are consumed.
5. Build sparse TF-IDF vectors: idf(t)=log((N+1)/(df(t)+1))+1. Direct
   catalogue terms have weight 2; associated concepts weight 1. Normalize
   vectors for cosine similarity.
6. Require coverage of every meaningful canonical query token. Score =
   0.85 × cosine + 0.15 × exact name phrase match. Stable ties: rating,
   subtotal, ETA (if known), dish ID. Return up to K results with matching
   terms and concept explanations.

For the small supplied catalogue an in-memory per-request sparse vector
representation is sufficient. Building and ranking vectors scales with the
number of eligible rows and their small vocabulary sizes, plus sorting the
matching rows. A production large catalogue can use a precomputed inverted
index and an evaluated neural reranker behind the same hard filters.

## API and testing

The additive `semantic_search` MCP tool maps to `POST /me/discover`.
Typed constraints are validated strictly; callers cannot supply a user ID.
This is **local sparse lexical/concept retrieval**, not a neural embedding
model, and no new network dependency or vector service is installed.

`python -m unittest twiggy_semantic.test_semantic -v`: 5 unit tests cover
aliases, exact/full coverage, deterministic ranking, reserved safety words,
constraint separation, and ignoring injected description fields.

`python -m twiggy_semantic.check`: real MCP loopback using official data.
Independent source data checks validate price, profile and explicit allergen
restrictions, diet, city, open status and ETA; invalid parameters, zero budget,
unknown concept, stale selection and explicit consent are checked.

`python check_all.py`: previous and new regression suites.
No claim of live LLM accuracy, neural retrieval, official hidden-test pass
rate, real allergy safety or guaranteed bonus marks. Full expanded brief
and bonus feature list still not supplied.
