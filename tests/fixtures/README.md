# Test Fixtures

## `amazon-v2-settlement-sample-inr.tsv`

- **Origin:** Public-domain (CC0 1.0 Universal) sample from
  `github.com/jackheaney95-design/marketplace-settlement-to-xero-myob-specs`
  (`samples/amazon-v2-settlement-sample.tsv`).
- **Important caveat:** The original sample is an **Australian** (`Amazon.com.au`, `AUD`)
  synthetic/reference Flat File V2 settlement export — **not** a real Amazon India export.
- **Modification made:** Only the `currency` column values were relabelled from `AUD` to `INR`
  so the parser's INR-only v0.1 check can exercise the V2 TSV layout, shipping credits,
  reimbursements, reserves, taxes, promotions, and summary row total (`298.94`). All other
  fields (`marketplace-name`, `amount`, `amount-type`, `amount-description`, dates, IDs) are
  unchanged from the upstream CC0 file.
- **Do not** treat this fixture as validation of real Amazon India Seller Central exports.
