# Explainable recommendations (Step 37)
Authenticated literal search, recommendations, semantic retrieval and alternative results carry an explanation generated from the merged profile/request filters and actual selected catalogue row. The account UI renders an expandable Why this dish? section. The old ranking, tool arguments, eligibility and checkout are unchanged.

Personalized scores use 50% catalogue rating, 30% dish preference, 15% cuisine preference and 5% price affinity; cold start uses rating only. Semantic scores use 85% TF-IDF similarity and 15% exact name bonus. Contributions are rounded to six decimals. Literal and alternative rankings are ordered rules, not probabilities, and have no invented numeric score. The ranking position is within the returned list. Budget headroom applies to the displayed subtotal, ETA to the simulated estimate. Catalogue tags cannot guarantee allergy safety. No raw history or private model reasoning is displayed.

Run `python -m unittest twiggy_explain.test_evidence -v` and `python -m twiggy_explain.check`. No provider key is needed.
