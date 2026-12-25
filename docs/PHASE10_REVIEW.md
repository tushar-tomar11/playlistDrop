# Independent review — Phase 10 security, privacy, abuse

Compared `MASTER_PROMPT.md` Phase 10 to the API, UI legal pages, rate limiter, and `docs/SECURITY.md`.

## Verdict

Phase 10 **acceptance criteria are met** for the self-hosted MVP. Public launch remains a legal gate (ADR-014), not an engineering hole.

## Tests executed

`ruff` pass, `pytest -q` → **71 passed** including headers, X-Forwarded-For ignored for resolve limits, IDOR 404. `npm run lint` / `npm run build` include `/abuse`.

## High (fixed)

| ID | Finding | Fix |
| --- | --- | --- |
| H1 | API responses lacked clickjacking/MIME/CSP headers | `SecurityHeadersMiddleware` |
| H2 | File downloads had no dedicated rate dimension | `download` limiter on archive and per-file GET |
| H3 | No abuse-reporting surface | `/abuse` plus footer link |

## Medium

| ID | Finding |
| --- | --- |
| M1 | Host `npm audit` still reports an eslint-config-next peer-chain issue; not an app RCE. Phase 14 CI audit. |
| M2 | OS-level egress firewall / non-admin ACL on `storage/` is operator configuration, not enforced in code. |
| M3 | `pip-audit` / npm audit in CI is Phase 14. |

## Acceptance criteria

| Criterion | Status |
| --- | --- |
| Critical security tests pass | Met (SSRF URL tests, CSRF, IDOR 404, headers, rate limit) |
| Unauthorized access prevented | Met |
| Resource limits enforced | Met (existing quotas + download RL) |
| Secrets not exposed | Met (no tokens in sessionStorage; errors user-safe) |
| No unresolved critical vulns in our code | Met |
| Compliance limitations documented | Met (`SECURITY.md`, terms, privacy, abuse) |
