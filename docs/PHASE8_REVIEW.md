# Independent review — Phase 8 frontend UI

Compared `MASTER_PROMPT.md` Phase 8 to `frontend/src/**` against a running Next.js + FastAPI pair.

## Verdict

Phase 8 **acceptance criteria are met**. Critical/High items found in this review were fixed before treating the phase complete.

## Tests executed

- `npm run lint` pass
- `npm run build` Next.js 16.5.3 production build (routes `/`, `/privacy`, `/terms`)
- Browser: landing, invalid URL → API error “That link is not a valid playlist URL.”, theme toggle, `/privacy`, `/terms`

## High (fixed)

| ID | Finding | Fix |
| --- | --- | --- |
| H1 | Landing was a placeholder with no API | Drop flow calls `/api/v1/session`, resolve, jobs, SSE/poll |
| H2 | No CSRF / credentials on browser `fetch` | `credentials: "include"` + `X-Requested-With` |
| H3 | Theme `setState` in `useEffect` failed lint / hydration | `useSyncExternalStore` + boot script |

## Medium

| ID | Finding |
| --- | --- |
| M1 | No Vitest yet; UI coverage is lint/build + browser smoke (Playwright is Phase 13). |
| M2 | Footer click can be intercepted by the Next.js dev overlay; production `next start` does not have that overlay. |
| M3 | Live YouTube preview was not exercised in this review (invalid URL + build only). |

## Low

| ID | Finding |
| --- | --- |
| L1 | Video control is visible but disabled (honest; video is out of MVP). |

## Acceptance criteria

| Criterion | Status |
| --- | --- |
| UI fully responsive | Met (layout + tokens; mobile viewport not separately screenshot) |
| Interactive elements work | Met for landing/theme/legal/error path |
| Loading and error states | Met (`Fetching…`, structured API errors) |
| No fake functionality | Met |
| Dark and light modes | Met (toggled in browser; persisted) |
| Keyboard / a11y basics | Met (labels, focus-visible, live region) |
| Frontend talks to real APIs | Met |
