# US-02 — error-message review (NFR-10)

Every user-facing error path in the API, with the exact wording it produces. NFR-10 asks that
errors be "clear and human-readable", and gives the register:

> "We couldn't read 2 items on this diet plan – tap to enter manually"

So each message is judged on three things: does it say **what happened**, in **plain words**,
and **what the user can do next**.

`backend/tests/test_error_messages.py` asserts that every message below is the message the code
actually returns, and that the wording here matches. Edit a string in the code and that test
fails until this document is updated — the review stays true instead of rotting.

Reviewed: 2026-09-22 (NUTRI-16, WP8).

## Authentication (FR-01, FR-04)

| Trigger | Status | Message | Verdict |
|---|---|---|---|
| Wrong email or password | 401 | `Invalid email or password` | Good. Deliberately does not say which was wrong — telling an attacker that an email exists is worse than the small loss of helpfulness. |
| Signing up with an email already in use | 409 | `An account with this email already exists` | Good. States the cause; the next step (log in instead) is obvious from the login screen. |
| Missing, malformed or expired token | 401 | `Invalid or expired token` | Adequate. The SPA never shows this — it drops the token and returns to login — so the user sees the login screen, not the string. |

## Meal photo (FR-05, FR-06)

| Trigger | Status | Message | Verdict |
|---|---|---|---|
| Uploading something that is not an image | 415 | `We can only read JPEG, PNG or WebP photos. Please choose another image.` | Good. Names the formats that do work and what to do. |
| Photo over the size limit | 413 | `That photo is too large. Please use one under 10 MB.` | Good. The limit is stated as a number, not "too large". |
| Vision model unavailable or failing | 503 | `We couldn't analyse this photo right now. Please try again.` | Good. "Right now" tells the user it is temporary; no upstream detail leaks. |
| Confirming against a photo that is not there | 404 | `Photo not found.` | Weak but unreachable in normal use — it needs a tampered `image_ref`. Left as is rather than writing a friendly message for a case no user hits. |
| Deleting a meal that is not there (or not theirs) | 404 | `Meal not found.` | Adequate. Same message whether it never existed or belongs to someone else, which is the point (SC-01). |

## Diet plan (FR-18, FR-20, FR-21)

| Trigger | Status | Message | Verdict |
|---|---|---|---|
| Uploading a non-PDF | 415 | `We can only read PDF diet plans. Please choose a PDF file.` | Good. |
| PDF over the size limit | 413 | `That file is too large. Please use a PDF under 10 MB.` | Good. |
| Extraction fails (no text layer and the model errors) | 503 | `We couldn't read this diet plan right now. Please try again or upload a different PDF.` | Good. Offers two different next steps, which matters because the cause may be the file rather than the service. |
| Opening the checklist with no confirmed plan | 404 | `No active diet plan yet. Upload a diet plan to get your daily checklist.` | Good. This is an empty state, not an error, and it says how to leave the empty state. |
| Plan read from a scanned document | — (warning) | `Read from a scanned document – please check every rule carefully.` | Good, and load-bearing: FR-20 requires the lower-confidence path to be flagged, and TR-02 depends on the user actually re-reading the rules. |
| Deleting a plan that is not there (or not theirs) | 404 | `Diet plan not found.` | Adequate, as above. |

## Checklist and quick tap (FR-24, FR-25)

| Trigger | Status | Message | Verdict |
|---|---|---|---|
| Ticking a slot no longer in the plan | 404 | `That checklist item is no longer part of your plan.` | Good. Explains the cause — the plan changed — rather than saying "not found". |
| Asking about a meal that is not there (or not theirs) | 404 | `We couldn't find what this question refers to.` | Good. |
| Answering with an option not on the list | 422 | `'<value>' is not one of the options for <question> (a, b, c)` | Developer-facing, and unreachable from the UI, where the options are buttons. Acceptable: it exists to stop a crafted request, not to be read by a user. |

## Connection

| Trigger | Status | Message | Verdict |
|---|---|---|---|
| The API cannot be reached | — (browser) | `We couldn't reach the server. Check your connection and try again.` | Good. Added 2026-12-07; the browser's own "Failed to fetch" was shown before. Pinned by `frontend/src/api/client.test.ts`. |

## Configuration (deployment)

| Trigger | Status | Message | Verdict |
|---|---|---|---|
| `GEMINI_API_KEY` not set | 503 | `AI features are not configured on this server.` | Good. Honest about it being the server's problem, not the user's. |

## Findings

1. **No message exposes an internal detail.** No stack trace, exception name, status code or
   upstream text reaches the user. The failing-model tests assert this directly.
2. **Every message a user can actually reach offers a next step.** The three that do not
   (`Photo not found.`, `Meal not found.`, `Diet plan not found.`) are unreachable without a
   tampered request, and their terseness is deliberate: SC-01 requires that "not yours" and
   "does not exist" be indistinguishable.
3. **Gap against NFR-10's own example.** The requirement's illustration is *partial* failure —
   "we couldn't read 2 items … tap to enter manually". The diet-plan parser currently has one
   failure mode: the whole extraction fails. Low-confidence rules are flagged individually on
   the review screen, which covers the intent, but there is no "N items unreadable" message.
   Recorded as a finding rather than fixed, since it would change the extraction contract.
