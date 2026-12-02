# Ledger service

A small repository-shaped fixture for T3. Orders flow through `services.orders`,
pricing rules in `libs.pricing`, and a cached ledger in `libs.ledger`. Reporting
reads the ledger's derived currency totals.
