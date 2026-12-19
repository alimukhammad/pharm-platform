# Authorized offline connector framework

Connectors are disabled for network fetching. A local administrator obtains
a file using an approved mechanism, records source and use authorization, and
stages its exact original bytes. The contract does not verify authenticity,
rights or expected cadence and does not select arbitrary URLs. No FHIR access.

Supported source IDs: mpa-reference-prices, state-register, un-comtrade.
Use the appropriate extension and true source publication/export date, not
file receipt date. If that date is unknown, use the manual import screen
without a source date. Example manifest (replace placeholder SHA and date):

```json
{
  "source_id": "mpa-reference-prices",
  "source_date": "2025-01-01",
  "sha256": "replace-with-exact-sha256",
  "authorized_use": true
}
```

Local operator with existing DATABASE_URL configured:
```sh
sha256sum /approved/private/source.xlsx
cd backend
python -m app.connectors /approved/private/manifest.json /approved/private/source.xlsx
```

This command needs direct DB operator access; it records the DataAdmin role,
not an individual identity. It checks the manifest shape, source allowlist,
extension, date, byte limit, hash and explicit permitted-use attestation.
It stages through the same parsers as manual upload. Duplicate source+hash
is idempotent. Reviewers must validate/approve eligible imports separately
and only trade may be promoted for aggregate research. FAILED is archived,
not published. Never use synthetic or patient-level files as source data.

Before enabling a live adapter: document authorized endpoint, response
formats, pagination, rate limits, data licensing, date/cadence, source owner
and provenance; mock network behaviors; implement bounded retrieval with
TLS, explicit URL allowlist, redirect restrictions, retries, backoff and
operator-reviewed activation. No verified automatic source integration
is claimed in this increment.
