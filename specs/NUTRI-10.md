# NUTRI-10 – WP2 Authentication & onboarding

**Plane:** https://app.plane.so/nutriai/browse/NUTRI-10/   **Branch:** nutri-10/auth-onboarding   **Covers:** FR-01, FR-02, FR-03, FR-04, NFR-06 (prepares NFR-09, SC-01)

## Goal

When this is done a new user opens the web app, creates an account with email and password, is taken through a short tap-only preference survey (dietary restrictions, goals), and lands on the home screen. Returning users log in and go straight to home. Every API call the SPA makes after login carries a signed JWT that identifies the user, and every endpoint except signup/login answers `401` when that token is missing, malformed or expired. Restrictions and goals are stored on the user record so WP3/WP4 can use them to filter suggestions.

## Scope

**In**
- Backend `auth` component: `POST /api/v1/auth/signup`, `POST /api/v1/auth/login`, `GET /api/v1/auth/me`, `PUT /api/v1/auth/preferences`.
- bcrypt password hashing; HS256 JWT issue/verify with `JWT_SECRET`; configurable lifetime (`JWT_EXPIRES_MINUTES`, default 1440).
- A `get_current_user` FastAPI dependency and its application to every mounted route except `/health`, signup and login (NFR-06) — including the WP1 placeholder `GET /api/v1/<component>/` routes.
- Fixed tap-only option catalogues for restrictions and goals, validated server-side (FR-02, NFR-09).
- Frontend: login/signup screen, onboarding survey screen (tap chips, no free text), bearer-token handling in the API client, token persisted in `localStorage`, automatic return to login on `401`.

**Out (deferred, with ID)**
- Using stored restrictions/goals to filter suggestions → NUTRI-11 / NUTRI-12 (WP3, WP4; second half of FR-02's acceptance criterion).
- Cross-user identifier checks ("other user's identifier" in SC-01) → verified per resource in WP3–WP6 when user-owned resources gain endpoints; SC-01's token half is covered here.
- Password reset, email verification, refresh tokens, logout endpoint (stateless JWT; logout is client-side token removal) → not in Phase 1 requirements.
- Rate limiting on login → NUTRI-15 (WP7 hardening).
- Account deletion (NFR-12) → NUTRI-15 / IT-05.

## Acceptance criteria

- [x] AC-1 (FR-01) `POST /api/v1/auth/signup` with a valid email and a password of ≥ 8 characters creates a `users` row with a bcrypt `password_hash` (never the plaintext), returns `201` with `{access_token, token_type: "bearer", user}`; a duplicate email returns `409` with a clear message; an invalid email or short password returns `422`.
- [x] AC-2 (FR-01) `POST /api/v1/auth/login` with correct credentials returns `200` with the same token envelope; wrong password, unknown email or an inactive account returns `401` with the same generic message ("Invalid email or password") so accounts cannot be enumerated.
- [x] AC-3 (FR-03) The issued token is an HS256 JWT signed with `JWT_SECRET`, carrying `sub` (user id), `iat` and `exp` (`now + JWT_EXPIRES_MINUTES`); `GET /api/v1/auth/me` with `Authorization: Bearer <token>` returns the calling user's `id`, `email`, `name`, `restrictions`, `goals`, `onboarding_completed`.
- [x] AC-4 (FR-04, NFR-06) Every route in the OpenAPI schema except `GET /health`, `POST /api/v1/auth/signup` and `POST /api/v1/auth/login` returns `401` with `WWW-Authenticate: Bearer` when the request has no `Authorization` header, a non-Bearer scheme, a malformed token, a token signed with a different secret, an expired token, or a token whose `sub` does not match an active user.
- [x] AC-5 (FR-02, NFR-09) `PUT /api/v1/auth/preferences` accepts `{restrictions: [...], goals: [...]}` where every value comes from the server's fixed catalogues (`GET /api/v1/auth/preference-options` lists them); unknown values return `422`; on success the user's `restrictions`, `goals` are stored and `onboarding_completed` is set to `true`; the updated user is returned.
- [x] AC-6 (FR-01, FR-02) The SPA shows a login/signup screen when no token is stored; after signup it shows the survey screen; after the survey (or after login for a user with `onboarding_completed = true`) it shows the home screen with the user's email and a "Log out" action. Invalid login shows the API's error message inline (FR-01 "clear error").
- [x] AC-7 (FR-03, FR-04) The frontend API client attaches `Authorization: Bearer <token>` to every request when a token is stored; on any `401` it clears the token and the app returns to the login screen.
- [x] AC-8 (NFR-09) The survey screen has no text input: restrictions and goals are toggled by tapping chips; "Continue" submits the selection (an empty selection is valid — "no restrictions").

## Design

### Backend (`backend/app/auth/`)

| File | Contents |
|---|---|
| `security.py` | `hash_password`, `verify_password` (bcrypt, cost 12); `create_access_token(user_id, settings) -> str`; `decode_access_token(token, settings) -> uuid.UUID` raising `InvalidTokenError` on bad signature / malformed / expired (UT-03). |
| `dependencies.py` | `get_current_user(credentials = Depends(HTTPBearer(auto_error=False)), db = Depends(get_db)) -> User` → `401` + `WWW-Authenticate: Bearer` on every failure path; `CurrentUser = Annotated[User, Depends(get_current_user)]`. |
| `schemas.py` | `SignupRequest(email: EmailStr, password: constr(min_length=8), name: str \| None)`, `LoginRequest`, `UserOut`, `TokenResponse`, `PreferencesRequest`, `PreferenceOptions`. |
| `preferences.py` | `RESTRICTIONS = ("vegetarian", "vegan", "pescatarian", "gluten_free", "lactose_free", "nut_allergy", "shellfish_allergy", "halal", "kosher", "low_sodium", "diabetic_friendly")`, `GOALS = ("lose_weight", "maintain_weight", "gain_muscle", "eat_healthier", "follow_diet_plan", "more_protein", "less_sugar")`, each with a display label. |
| `router.py` | The four endpoints plus `GET /preference-options`; placeholder `GET /` kept and protected. |
| `app/main.py` | Other component routers get `dependencies=[Depends(get_current_user)]` when included, so NFR-06 holds for routes added in WP3–WP6 without each WP remembering to add it. |
| `app/config.py` | `jwt_expires_minutes: int = 1440`. `.env.example` documents it. |

Dependencies added: `bcrypt`, `PyJWT`, `pydantic[email]`. (NUTRI-9's spec pencilled in python-jose; PyJWT is chosen because it is actively maintained and has no extra crypto deps for HS256.)

Emails are normalised to lower-case before storage and lookup. No schema change: `users` already has `email`, `password_hash`, `name`, `restrictions`, `goals`, `active`, `onboarding_completed` (NUTRI-9 AC-4).

### Frontend (`frontend/src/`)

| File | Contents |
|---|---|
| `api/client.ts` | `setToken/getToken/clearToken` (localStorage key `nutrisense.token`); `request()` adds the bearer header and throws `ApiError{status, message}`; on `401` clears the token and notifies `onUnauthorized` subscribers. `signup()`, `login()`, `getMe()`, `getPreferenceOptions()`, `updatePreferences()`. |
| `auth/AuthContext.tsx` | Holds `user`, `loading`; on mount calls `getMe()` if a token exists; exposes `login`, `signup`, `logout`, `refreshUser`. |
| `screens/LoginScreen.tsx` | Email + password form with a Sign up / Log in toggle; shows `ApiError.message` inline. |
| `screens/OnboardingScreen.tsx` | Two chip groups from `getPreferenceOptions()`, "Continue" button. |
| `screens/HomeScreen.tsx` | Placeholder home: greets the user's email, "Log out". WP3+ replace the body. |
| `App.tsx` | `!user → Login`, `user && !onboarding_completed → Onboarding`, else `Home`. |

No router library; three screens switched on auth state is enough for WP2 and avoids a dependency decision that WP3–WP6 can make with more screens in hand.

## Tests

| Test ID | Verifies | Type |
|---|---|---|
| UT-03 `test_valid_token_yields_user_id`, `test_expired_token_rejected`, `test_malformed_token_rejected`, `test_wrong_secret_rejected` | AC-3, AC-4 | pytest, no DB |
| WP2-T01 `test_password_hash_is_bcrypt_and_verifies`, `test_wrong_password_does_not_verify` | AC-1 | pytest, no DB |
| WP2-T02 `test_preferences_catalogue_rejects_unknown_values` | AC-5 | pytest, no DB |
| IT-01 `test_signup_creates_user_and_returns_token`, `test_signup_duplicate_email_409`, `test_login_ok`, `test_login_wrong_password_401`, `test_me_with_token`, `test_me_without_token_401`, `test_me_with_invalid_token_401`, `test_preferences_stored_and_onboarding_completed` | AC-1, AC-2, AC-3, AC-5 | pytest + Postgres (`TEST_DATABASE_URL`, skipped when unset) |
| SC-01 `test_every_protected_route_rejects_missing_token[route]`, `test_every_protected_route_rejects_expired_token[route]` | AC-4 | pytest, parametrised over OpenAPI paths minus the public three |
| WP2-T03 `client.test.ts`: bearer header attached when token stored; 401 clears token and fires `onUnauthorized` | AC-7 | Vitest |
| WP2-T04 `LoginScreen.test.tsx`: submits credentials; renders API error inline | AC-6 | Vitest + RTL |
| WP2-T05 `OnboardingScreen.test.tsx`: renders chips, no `<input type="text">`, submits tapped values | AC-5, AC-8 | Vitest + RTL |
| WP2-T06 `App.test.tsx`: no token → login; token + `onboarding_completed=false` → survey; `true` → home | AC-6 | Vitest + RTL (mocked client) |
| Manual walkthrough: `docker compose up`, sign up, survey, refresh keeps session, log out | AC-6, AC-7 | recorded in Plane comment |

Tests carry their ID (UT-03, IT-01, SC-01, WP2-Txx) and the AC/requirement ID in the docstring or test name.

## Open questions

1. **Password vs PIN.** CONTEXT.md §2 says "PIN/password login"; FR-01 says account/login. Assumption: email + password (≥ 8 chars), no PIN mode in Phase 1.
2. **Token lifetime.** Assumption: 24 h, configurable via `JWT_EXPIRES_MINUTES`. No refresh tokens (not required by any FR).
3. **Token storage in the SPA.** Assumption: `localStorage`. Cookie-based storage would need CSRF handling and CORS credentials across the two dev ports; deferred unless WP9 deployment puts both behind one origin.
4. **CORS.** The Vite dev server (5173) calls the API (8000) cross-origin; `CORSMiddleware` allowing `http://localhost:5173` (configurable `CORS_ORIGINS`) is added here since login is the first real cross-origin call.
5. **Catalogue values.** The restriction/goal lists above are a proposal; they are data, not schema, so they can be extended later without migration.

All five assumptions accepted on 2026-09-21 (user replied "go"). Found during implementation:

6. **JWT secret length.** PyJWT 2.10+ warns (and our test config errors) on HS256 keys under 32 bytes, so `Settings.jwt_secret` now enforces `min_length=32`; `.env.example` already told users to generate 32 hex bytes.
7. **Manual walkthrough (2026-09-21, Compose on ports 8010/5183).** Invalid login → "Invalid email or password" inline; signup → survey → home; refresh keeps the session; log out empties `localStorage` and returns to login; `users` row holds bcrypt hash, `["nut_allergy","vegan"]`, `["lose_weight"]`, `onboarding_completed = true`.
