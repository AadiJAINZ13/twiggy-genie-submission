# Availability Inspector

When an exact catalogue search returns zero matches, the Decision tab presents cumulative dish counts from the effective city through open restaurants, name/cuisine/restaurant, diet, catalogue allergen exclusions, spice, quantity-aware budget, and simulated ETA.

- Successful searches and empty pagination pages do not run the diagnostic.
- The stages reuse the same SQL predicates as the actual search. The final zero comes from the existing exact search, including its ETA calculation.
- Saved profile caps and exclusions are already merged by the authenticated search endpoint.
- Counts are aggregates, not independent counterfactuals or alternative suggestions. The first empty stage is order-dependent and not necessarily the only constraint limiting results.
- Nothing is relaxed, added to a cart, or ordered. Catalogue tags are not a guarantee of allergy safety.
- Existing alternatives and negotiation remain explicit user actions.
- Original data and sample scoring rules are unchanged.

Run the search and inspector tests, JavaScript UI mock, and full release gate before publishing.
