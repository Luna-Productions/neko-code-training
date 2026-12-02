# Architecture

`app.cli` builds an empty report. `services.orders` records sales and refunds.
Pricing is computed by `libs.pricing.rules`. The ledger stores entries and keeps
two derived values: the grand total and a per-currency breakdown. Reporting reads
only those derived values.
