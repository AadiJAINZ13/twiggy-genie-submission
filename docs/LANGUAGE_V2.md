# Roman-Hindi parser v2

Step 80 exposed six safe rejections among 12 exploratory natural-language variants. V2 extends only bounded syntax: common request-word and currency spellings, adjacent number/currency and number/minute units, explicit plural aliases, English number words in mixed requests, and the explicit phrase N rupaye ke budget mein.

No arbitrary fuzzy matching or ingredient spelling correction is added. Decimal/separator errors, unknown exclusions, multiple conflicting values and checkout-like messages still reject rather than partially execute. The explicit limits, quantity bounds, saved profile constraints and manually confirmed simulated checkout remain unchanged.

The original 70 handwritten benchmark cases and expected outcomes are unchanged; the existing 12 coverage cases now form a regression gate. New positive and adversarial variants test the generalized grammar. Because these changes were developed against the observed misses, the result is a regression result, not a held-out accuracy estimate or official score.
