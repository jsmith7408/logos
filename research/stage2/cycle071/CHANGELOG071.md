# Cycle 071 — End-to-end reviewer authorization composition

- Added governed_registration071.py to compose the Cycle 070 time/scope/revocation-aware reviewer registry with the Cycle 069 Ed25519 receipt verifier.
- A caller can no longer supply an arbitrary reviewer->key dictionary to this entry point; it derives the key map from validated reviewer records.
- Invalid, expired, revoked, out-of-scope or fingerprint-mismatched receipts are rejected before persistent registry invocation.
- Successful verification delegates durable recording to the existing held-out SQLite registry.
- Added five integration-boundary tests covering authorized key mapping, revoked-key rejection, valid-signature routing, fingerprint mismatch, and scope rejection.
- No test execution is claimed in this cycle; source and tests are published for execution in the repository environment.
- No external reviewer receipt or independently authored benchmark dataset was available. No independent evaluation or stage promotion is claimed.
