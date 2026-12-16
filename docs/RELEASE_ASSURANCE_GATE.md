# Bounded release assurance gate

The deterministic gate validates approval and identities, executes planned traces, tracks 14 required subcases under nine obligations, and confirms discrepancies with two fresh executions. BLOCK takes precedence for replay-confirmed semantic violations. HOLD covers invalid approval or identity, incomplete required subcases, invalid execution, replay uncertainty and exhausted budgets. PASS requires all required subcases SATISFIED or semantically INAPPLICABLE with a reason, no confirmed violation and bound contract, candidate and fixture identities.

The positive below-limit subcase is INAPPLICABLE only when the governing limit is one minor unit: no positive integer lies below it. Planner failure alone is never inapplicability. The gate records trace and operation budgets, planned and executed traces, replay count, reasons, satisfied and unresolved subcases. PASS means only bounded assurance for the synthetic refund grammar and chosen candidate; it is not a general security guarantee.

CLI exit codes: 0 for PASS or successful inspection, 2 for HOLD or contract validation failure, 3 for BLOCK, and 4 for input or infrastructure errors.
