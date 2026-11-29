# Cycle 081 — Native neural-guided adaptive CSP

- Verified 19 inherited Cycle 080 manifest entries. Historical modules retained in history081.
- Added constraints_adaptive, with exact arc propagation and iterative exhaustive search. Removes the legacy fixed 8-variable and 16-value domain limits for this new operation. The common input, resource, integer, deadline and output limits remain. Legacy constraints operation unchanged.
- Native 4→8→1 ReLU network trained from scratch on 2,700 synthetic candidate labels; separate generated evaluation: 762/900 correct versus 589/900 majority baseline. Seeds 8101, 8102, 8103; 18 epochs. Neural score only orders candidates; cannot prune or certify. No demonstrated speed advantage.
- Exact oracle comparison on 100 generated CSPs in both neural and non-neural modes. 64-variable and 256-value domain examples solved. 75 targeted source tests passed. Offline wheel installed with reused dependencies; existing pytest used after venv lacked pytest.
- No external AI inference, independent certification, full current root regression, or stage promotion. No V5 changes. The new operation is a hybrid constraint solver, not a general language model.
