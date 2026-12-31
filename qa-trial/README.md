# One-shot QA worker

Run from a trusted checkout with Python 3.11 or 3.12. The checked-in ticket selects a code snapshot and an allowlist of files, including the UI assets. The older request.json is historical and ignored.

    python3 -I qa-trial/bridge.py --setup

This uses a temporary environment with the two requirements files. Tests use simulated records. The worker saves automated.json and private.log under ~/.nutrition-qa/<revision>. Exit codes for completed runs are 0 for pass, 1 for failure and 2 for blocked. A missing report is never a pass.

Optional flags can be added to the first call or a later invocation. A completed report is reused on the same machine.

* --review asks the local xiejiang agent for a review of the eight statuses. It may use the configured model. Inspect review.log locally. A returned CLI call does not prove delivery to any chat.
* --publish requires authenticated gh with repository write access. The revision and statuses are public, and GitHub can associate the push with the authenticated account. The worker creates a new result file only on nutrition-phase1-test. It never replaces an existing result.

No scheduler or listener is installed. The worker refuses a changed ticket until a reviewed worker with a matching pin is installed. A claim without a receipt requires manual inspection. Do not delete a claim while a run may be active. Local de-duplication does not coordinate multiple machines.

Run worker unit tests in qa-trial with python3 -m unittest test_bridge.
