# Roman-Hindi / Hinglish search

A bounded, fully consumed grammar supports mixed Hindi-English search requests offline. Examples:

- `mujhe do dosa chahiye 300 rupaye tak 30 minute ke andar bina peanut`: quantity 2, inclusive total budget INR 300, ETA <= 30, peanut exclusion.
- `mujhe shakahari dosaa 250 rupaye se kam`: vegetarian catalogue preference, literal dosa alias and strict INR 249 ceiling.
- `sirf idli dikhao aur 20 minute mein aur bina dairy`: edit the current search while preserving other fields and adding the exclusion.

Approved literal spelling aliases are finite; allergy labels are never fuzzy-matched. Any unrecognized clause or repeated scalar field causes clarification, not a partial search. No writes or checkout actions are translated. The parser does not send these supported phrases to an external provider. It does not claim unrestricted Hindi comprehension.

Saved account constraints are enforced downstream as before. The catalogue labels are not a guarantee of allergy safety and all orders are simulated. The original evaluation dataset and expected answers are unchanged. The independent tests execute through the normal guardrail suite.
