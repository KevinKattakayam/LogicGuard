# Supported contract consistency checking

The Phase 1 validator checks schema, missing clauses, unsupported rules, version chain, approval identity and explicit protected-invariant conflict. Phase 4 adds source-level static conflict detection, contradictory authoritative field assignments, unsupported terminal reopening or retrospective payout invalidation, and executable conflict witnesses for pending and approved rule pairs. An executable witness is a valid typed transition trace whose reference outcomes differ under the two asserted supported rules.

A bounded search failure is not proof of consistency. Unsupported aggregate alternatives remain unresolved because the grammar only supports active-cap semantics for new payouts. General natural-language satisfiability and arbitrary symbolic contradiction synthesis are outside scope. No solver dependency was added.
