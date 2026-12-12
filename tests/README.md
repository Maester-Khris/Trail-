# UI integration check

From the repository root, run `node tests/ui-integration.test.js`.

This offline check verifies existing UI IDs, data attributes, JavaScript and
backend files against the current branch base. It exercises selected UI
rendering, navigation, initialization, replay and run-control paths using fabricated responses;
it does not start the application, contact websites, or use real data.
The legal-letter initializer is suppressed only in the test's in-memory copy.
It does not test the legal-letter flow, or a real browser run.
