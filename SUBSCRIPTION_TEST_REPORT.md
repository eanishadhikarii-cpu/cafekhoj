# Subscription Test Report

## Environment and results

This report reflects checks performed in the current workspace, not a launch certification.

| Check | Result | Detail |
| --- | --- | --- |
| Frontend TypeScript | Passed | `frontend/node_modules/.bin/tsc.cmd --noEmit` completed with no diagnostics. |
| Frontend production build | Blocked | `npm.cmd run build` reached Vite but the sandbox denied access while esbuild read the parent directory/config. |
| Django system check | Blocked | `backend/.venv` does not contain the declared `cloudinary` package; URL import fails before checks run. |
| Migration drift check | Blocked | Same missing `cloudinary` dependency prevents Django initialization. |
| Backend test suite | Blocked | `pytest` lacks the declared `pytest-django` plugin (so `--ds` is unrecognized); the plain run cannot initialize Django settings. Django checks also fail because `cloudinary` is missing from `backend/.venv`. |
| PostgreSQL concurrency / end-to-end | Not run | No configured PostgreSQL test service was available in this session. |

The subscription tests in `backend/tests/test_subscriptions.py` cover request authorization, admin assignment/snapshots, and expiry/idempotency in addition to existing lifecycle API paths, but the brief's full matrix (including PostgreSQL concurrency, renewal variants, direct expired-feature API attempts, and full frontend/end-to-end coverage) is not yet covered. Do not treat the feature as launch-ready until dependencies are restored, the backend suite is expanded and passes against PostgreSQL, and end-to-end/API authorization checks are run.

## Reproduction

From `backend`, install `requirements.txt` and `requirements-dev.txt` into the project environment, configure a disposable `TEST_DATABASE_URL` for PostgreSQL CI when available, then run Django checks, migration checks, and pytest. From `frontend`, run `npm.cmd run build` (or `npm run build` on a shell that permits npm scripts). The current attempt at plain pytest failed during collection because `pytest-django` is absent and `DJANGO_SETTINGS_MODULE` was not configured.
