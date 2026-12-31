# Phase 0 baseline: backend tests before any rebuild

Run on 30 December 2026 in throwaway Docker containers (Python 3.12, ARM) with no network
and dummy credentials, so no real database, Redis or Razorpay account was reachable.
Libraries were the newest versions allowed by `backend/requirements.txt`, which pins none.

| Run | Collected | Passed | Failed | Skipped |
| --- | --- | --- | --- | --- |
| Original code, whole suite together | 367 | 357 | 1 | 9 |
| Cleaned v2 copy, each file separately | 367 | 358 | 0 | 9 |

## The failure

`test_premium_calculation_pipeline.py::TestInference::test_inference_with_sample_features`
fails only when an earlier test has already tried to load the premium model.

The saved model `models/v1/hgb_premium_v1.pkl` can't be loaded by scikit-learn 1.10.0
(`No module named '_loss'`). `load_ai_model()` hides this by returning the text `"FAILED"`.
On its own the test file passes.

The fraud model `stage2_isolation_forest.pkl` (saved with scikit-learn 1.6.1) also fails to load.
The payout model loads, with a version warning.

Fix: pin library versions, and retrain and save the models with those versions.

## What these numbers don't show

- 8 of the 23 `test_*.py` files contain no tests that pytest runs. `test_eligibility.py` is empty.
- 8 of the 9 skips say they are covered by `test_api_premium_integration.py`, which has no tests pytest runs.
- The database is replaced by mocks, so wrong table and column names are not caught.
- No test covers a disruption becoming a saved claim and a payout.
