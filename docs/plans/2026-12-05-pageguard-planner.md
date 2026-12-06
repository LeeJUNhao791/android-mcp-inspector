# PageGuard Inspector integration

Approved plan: additive read-only tool invokes pinned Toolkit, preserves complete reports and returns patch text from temporary artifacts. Existing tools remain compatible.

1. Add real stdio tests; verify missing-tool failures.
2. Add forwarding, report/patch contract checks and private temporary cleanup.
3. Verify statuses, evidence, patches and input hashes; run full Inspector and vendored suites.
4. Document both languages and pin compatible Toolkit in CI, independently review, commit/push/merge and prepare compatible paired sources.
