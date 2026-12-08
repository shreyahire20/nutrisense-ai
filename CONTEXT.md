# NutriSense AI – Interactive Nutrition Assistant

Consolidated context from the Phase 1 Conception Report (v1.0.0 – Revised Conception Baseline), IU International University of Applied Sciences, course "Project: Software Engineering". Student: Shreya Hire (42311499). Tutor: Naghmeh Niknejad. Planned window: 1 August – 25 September 2026.

This file is the project context. Requirement IDs, test IDs and work-package IDs below are the ones used throughout the report and must be preserved in code comments, commits and Plane items.

---

## 1. Concept

Web-based nutrition-tracking assistant that reduces manual typing. Instead of typing meals or questions into a chat box, the app works through **uploads and simple taps**:

- Upload a **meal photo** → AI identifies food items, estimates portions → user confirms/corrects → nutrition values from a trusted database → meal logged.
- Upload a **nutritionist's diet-plan PDF** → AI extracts targets and restrictions → user reviews side-by-side, edits, confirms → plan becomes a **recurring daily checklist**.
- **Quick-tap questions** collect context (hunger, mood, restrictions) with no free-text input.

Core principle: **confirmation-before-commit**. Nothing AI-derived is persisted until the user reviews and confirms it. Every AI-derived value carries a visible **confidence indicator**. Nutrition numbers are never invented by the model; they trace to a food-database record.

### Objective and goal
- Objective: a web-based nutrition assistant that reduces manual typing. Meal photos and diet-plan PDFs are the main inputs.
- Goal: log a meal from a photo in **< 15 seconds including confirmation**; convert a nutritionist's PDF into a daily checklist without retyping every item. Architecture must stay extensible for receipts, barcodes, wearables, social.

### Problem statement
Keeping a food diary takes effort: search foods one by one, estimate portions, and separately try to follow a nutritionist's plan. These are related but handled separately. Users abandon apps because logging is repetitive; PDFs from nutritionists stay unread. Research shows photo/computer-vision dietary assessment reduces self-reporting burden but still struggles with recognition, portion estimation and real-world accuracy.

### Target users

| User group | Description | Value provided |
|---|---|---|
| Everyday tracker | Wants to eat better; logs inconsistently because typing is tedious | Photo-based logging in seconds, tap-based confirmation, no manual database search |
| Nutritionist-plan follower | Has a PDF diet plan; re-reads it manually or not at all | PDF becomes a recurring daily checklist, reviewed once and reused daily |

### Scope

**In scope (MVP):**
- Account onboarding with PIN/password login and a short quick-tap preference survey (dietary restrictions, goals).
- Meal photo logging: upload photo, identify items, estimate portions, confirm/correct, get nutrition from trusted DB.
- Diet-plan PDF ingestion: extract meal targets and restrictions, convert confirmed plan into recurring daily checklist.
- Quick-tap question framework for short contextual questions without typing.
- Searchable meal history and a simple nutrition dashboard.

**Out of scope (future phases):**
- Grocery-receipt analysis (OCR line items, category insights, healthier swaps) – deferred as a third independent AI pipeline (FR-13–FR-17 reserved).
- Barcode scanning / packaged-product DB (FR-F1).
- Wearable / fitness-tracker sync (FR-F2).
- Social/community features (FR-F3).
- Automated grocery re-ordering / e-commerce (FR-F4).

MoSCoW protects the fixed Waterfall baseline: confirmation and safety requirements are Must; enhancements can be deferred without changing the core objective.

### Project organization
Individual project; all roles (project lead/planner, requirements analyst, software developer, tester/QA, technical writer) performed by the same developer.

---

## 2. Risks and mitigations

### Technical

| ID | Risk | Prob. | Impact | Mitigation |
|---|---|---|---|---|
| TR-01 | Vision model misidentifies foods or portions → wrong calories | High | High | Always show confidence + one-tap correction; never treat model output as final without confirmation (FR-08); evaluate on labelled test set before demo |
| TR-02 | PDF parsing misses/misreads a restriction (e.g. allergy) → unsafe checklist | Medium | High | Mandatory side-by-side confirmation before activation (FR-21); no auto-activation |
| TR-03 | External AI cost/latency breaks the ≤15 s goal (NFR-08) | Medium | Medium | Cache/reuse nutrition lookups; async processing with loading state for slower PDF flows |
| TR-04 | Solo dev new to integrating two AI pipelines | Medium | Medium | Time-boxed spike per pipeline early (WP3, WP5); fall back to simpler heuristic if spike overruns |

### Business / project

| ID | Risk | Prob. | Impact | Mitigation |
|---|---|---|---|---|
| BR-01 | Scope creep (barcodes, wearables, social) | High | High | MoSCoW freeze with explicit Won't list (FR-13–17, FR-F1–F4); new ideas logged for later |
| BR-02 | Users don't trust AI calories | Medium | Medium | Transparency by design: confidence + correction path everywhere (NFR-05); never silently overwrite a correction |
| BR-03 | Illness/exam load stalls timeline | Medium | High | Buffer before deadline; Must-haves implemented first |
| BR-04 | Waterfall: AI accuracy limitation discovered late | Medium | High | Feasibility checks with sample data during conception/design; formal acceptance criteria; reserved hardening window |

---

## 3. Methodology

**Waterfall** (Royce 1970; Sommerville 2016): conception & requirements → system design → implementation → testing → deployment/documentation. Each phase output is reviewed before becoming the next baseline. Chosen because: fixed academic scope and deadline; clear phase deliverables; single developer (no Scrum ceremony benefit); requirement-to-test traceability; AI uncertainty handled with feasibility checks + acceptance criteria + hardening buffer.

Phase gates:
- Phase 1 complete when conception baseline accepted.
- Phase 2 complete when detailed architecture, interfaces, data structures frozen.
- Phase 3 complete when planned MVP modules implemented.
- Phase 4 complete when Must-have requirements pass tests and critical AI accuracy issues addressed.
- Phase 5 complete with deployable demo and final docs.

---

## 4. Requirements

### 4.1 Functional requirements

| ID | Requirement | Priority | Actor | Acceptance criterion |
|---|---|---|---|---|
| FR-01 | Users create an account and log in | Must | User | Valid login opens home screen; invalid login rejected with clear error |
| FR-02 | New users complete a short quick-tap onboarding survey (dietary restrictions, goals) | Must | User | Restrictions/goals stored and used to filter later suggestions |
| FR-03 | Signed session token issued on successful login | Must | System | Every later API request carries the token, which identifies the user |
| FR-04 | Requests with missing/invalid/expired tokens are rejected | Must | System | Protected endpoints return HTTP 401 without a valid token |
| FR-05 | User uploads a meal photo from camera or file picker | Must | User | Image accepted and sent for processing within 2 s |
| FR-06 | System identifies food items in the photo via a vision model | Must | System | Detected items returned with a confidence score per item |
| FR-07 | System estimates portion size using a plate-size heuristic (tap: small/medium/large) | Must | System | Portion estimate attached to each detected item before nutrition is computed |
| FR-08 | Detected items and portions shown for confirmation before logging | Must | User | No meal logged until user taps Confirm; edits possible before confirming |
| FR-09 | User can correct a misidentified item or adjust a portion via tap controls | Must | User | Corrected item replaces the detected one and recalculates nutrition |
| FR-10 | Nutrition values (calories, protein, carbs, fat) computed from a trusted food database, not invented by the AI | Must | System | Every logged item's nutrition traces to a food-database record |
| FR-11 | Confirmed meal saved to meal history with timestamp | Must | System | Meal appears in history immediately after confirmation |
| FR-12 | Multi-item plates segmented into separate editable items | Could | System | Plate with 3 distinct foods returns 3 editable entries |
| FR-13–FR-17 | Grocery-receipt upload, OCR line items, category matching, summary, healthier swaps | Won't | – | Deferred; IDs reserved |
| FR-18 | User uploads a diet-plan PDF from a nutritionist | Must | User | File accepted and parsing begins |
| FR-19 | System extracts structured targets and restrictions (meal slots, macro targets, avoid-list) from PDF text | Must | System | Extracted rules returned as structured data, not free text |
| FR-20 | If PDF is scanned/image-only, fall back to multimodal extraction via Gemini | Could | System | Scanned PDF still produces an extraction, flagged lower-confidence |
| FR-21 | Extracted plan shown for side-by-side review before activation | Must | User | Nothing added to active plan until user taps Confirm |
| FR-22 | User can edit any extracted rule (add/remove restriction, adjust target) before confirming | Must | User | Edited values, not raw extraction, are saved on confirm |
| FR-23 | On confirmation, plan converted into a recurring daily checklist template | Must | System | New checklist instance generated automatically each day from the template |
| FR-24 | User taps to mark each checklist slot done for the day | Must | User | Tapped slot updates to "done" and persists for that day |
| FR-25 | System asks a single quick-tap question at contextually relevant moments (e.g. hunger after a meal log) | Must | System | At most one question per triggering event; tap-only input |
| FR-26 | Quick-tap responses linked to the meal/day they relate to | Should | System | Stored response references its originating meal or day ID |
| FR-27 | Users can search meal history by date | Could | User | Matching entries returned within 2 s |
| FR-28 | Simple daily/weekly nutrition summary on a dashboard | Could | User | Totals match the sum of that period's logged meals |
| FR-F1 | Barcode scanning / packaged-product DB | Won't | – | Deferred |
| FR-F2 | Wearable / fitness-tracker sync | Won't | – | Deferred |
| FR-F3 | Social/community | Won't | – | Deferred |
| FR-F4 | Grocery re-ordering / e-commerce | Won't | – | Deferred |

### 4.2 Non-functional requirements

| ID | Category | Requirement | Verification |
|---|---|---|---|
| NFR-01 | Performance | Meal photo returns identification results within 5 s under normal load | Latency measurement against vision API |
| NFR-02 | Performance | Confirmed meal logging (incl. nutrition lookup) completes within 1 s | API response-time measurement |
| NFR-03 | Performance | Diet-plan PDF extraction completes within 20 s for a typical two-page text plan | Latency across sample PDFs |
| NFR-04 | Reliability | No meal or plan saved without explicit user confirmation step | Code/flow review; test that unconfirmed data is never persisted |
| NFR-05 | Data integrity | Every AI-derived value (food ID, portion, PDF extraction) carries a confidence indicator visible to the user | UI review across all input flows |
| NFR-06 | Security | All endpoints except login/signup require a valid session token | Unauthenticated request returns 401 |
| NFR-07 | Security | Uploaded meal photos and PDFs encrypted at rest | Storage configuration review |
| NFR-08 | Usability | Meal logged from photo upload to confirmed entry in ≤ 15 s for a single-item meal | Usability walkthrough with interaction/time count |
| NFR-09 | Usability | Quick-tap questions never require typed input | UI review of every question type |
| NFR-10 | Usability | Errors are clear and human-readable (e.g. "We couldn't read 2 items on this diet plan – tap to enter manually") | Manual review of error paths |
| NFR-11 | Maintainability | Vision and document-extraction integrations isolated behind their own service interfaces, independently replaceable | Architecture / code-structure review |
| NFR-12 | Privacy | Users can delete any uploaded photo/PDF and its derived data on request | Deletion-flow test confirming removal |
| NFR-13 | Maintainability | Database schema managed with versioned migrations | Migration-history inspection |
| NFR-14 | Auditability | Every logged meal and checklist confirmation records the acting user and a timestamp | Schema and sample-data inspection |
| NFR-15 | Portability | Works without feature loss in current Chrome, Firefox, Safari, Edge | Cross-browser walkthrough of Must-have journeys |

---

## 5. Development plan (original report dates)

| Work package | Start | End | Module | Requirement IDs |
|---|---|---|---|---|
| Phase 1 – Conception & requirements | 01 Aug | 10 Aug | Scope, requirements, risks, architecture baseline | All FR/NFR |
| WP1 – Detailed design & project setup | 11 Aug | 17 Aug | Architecture, schema, repo, CI | Foundation |
| WP2 – Authentication & onboarding | 18 Aug | 23 Aug | Auth module | FR-01–FR-04 |
| WP3 – Meal photo pipeline (Gemini) | 24 Aug | 02 Sep | Vision integration | FR-05–FR-10, FR-12, NFR-01 |
| WP4 – Nutrition database integration | 30 Aug | 03 Sep | Nutrition lookup | FR-10–FR-11 |
| WP5 – Diet-plan PDF parser | 04 Sep | 10 Sep | PDF parsing | FR-18–FR-23, NFR-03 |
| WP6 – Quick-tap, checklist & history | 11 Sep | 14 Sep | Shared UI / checklist | FR-24–FR-28, NFR-09 |
| WP7 – System testing & hardening | 15 Sep | 19 Sep | All modules | NFR-01–NFR-15 |
| WP8 – AI accuracy & usability validation | 20 Sep | 22 Sep | AI-dependent flows / UX | FR-06, FR-19; NFR-01–NFR-05 |
| WP9 – Deployment & documentation | 23 Sep | 25 Sep | DevOps, cloud host, final docs | NFR-06, NFR-07, NFR-13 |

**Actual status (12 Sep 2026):** implementation had not started; WP1–WP9 compressed into 12–25 Sep. Plane items NUTRI-9 … NUTRI-17 carry the revised dates.

Dependencies: WP1 freezes design/setup → WP2 auth required by later user-specific features → WP3 establishes confirm-before-commit interaction, overlaps WP4 once nutrition-lookup interface is stable → WP5 adds second upload pipeline → WP6 integrates checklist/quick-tap/history → WP7+WP8 are the formal test phase → WP9 only after release baseline is stable.

---

## 6. Analysis models

### 6.1 Use cases (actor: User; Nutritionist is external/offline and provides the PDF)
- Log in (onboarding)
- Upload meal photo → *triggers* Identify food & estimate nutrition → *triggers* Confirm / correct detected items
- Upload diet-plan PDF → *triggers* Review extracted plan (confirm) → *triggers* Generate daily checklist
- Answer quick-tap question
- View meal history
- View nutrition dashboard

### 6.2 Domain model (UML)

```
User            1 ──creates──> 0..* MealLog       1 ──contains──> 1..* FoodItem
User            1 ──owns────> 0..* DietPlan      1 ──generates─> 0..* ChecklistInstance
QuickTapResponse ──references via linked_entity_id──> MealLog | DietPlan
```

| Entity | Attributes |
|---|---|
| User | id: UUID, name: String, restrictions: [String], active: Boolean |
| MealLog | id: UUID, source: Enum(photo/manual), image_ref: String, total_nutrition: JSON, timestamp: DateTime, user_id: UUID, status: Enum |
| FoodItem | id: UUID, label: String, confidence: Float, portion: JSON, nutrition: JSON |
| DietPlan | id: UUID, source_file: String, restrictions: [String], daily_targets: JSON, checklist_template: JSON, user_id: UUID, confirmed: Boolean |
| ChecklistInstance | id: UUID, date: Date, slot_statuses: JSON, plan_id: UUID |
| QuickTapResponse | id: UUID, question_id: String, response: JSON, linked_entity_id: UUID, created_at: DateTime |

(Add auth fields – email/password hash – and audit fields – created_by, created_at – per FR-01/NFR-14 in the detailed design.)

---

## 7. Architecture (C4)

### Level 1 – System context
- **User** (person) → **NutriSense AI** (software system) over HTTPS: uploads photos/PDFs, reviews and confirms.
- **Nutritionist** (person, external): produces the diet-plan PDF offline; never uses the system. Dashed person-to-person link to User.
- **Google Gemini API** (external): multimodal food identification + structured extraction from PDFs [HTTPS/REST].
- **USDA FoodData Central** (external): authoritative calorie and macronutrient values [HTTPS/REST].

### Level 2 – Containers
| Container | Tech | Role |
|---|---|---|
| Web Application | React 18, TypeScript (Vite) | SPA: upload, review, confirm, checklist screens. Calls API [JSON/HTTPS, JWT bearer]. Never contacts external services directly |
| API Application | FastAPI, Python 3.11 | REST endpoints, JWT verification middleware on every protected request, orchestration of AI calls and business rules |
| Database | PostgreSQL 16 | Users, meal logs, food items, diet plans, checklist instances [SQL, TCP 5432] |
| Object Storage | Encrypted blob store on deployment platform | Uploaded meal photos and diet-plan PDFs (NFR-07) |

Only the API Application talks to the DB, object storage and the two external systems. Auth is middleware inside the API, not a separate gateway.

### Level 3 – API components
| Component | Responsibility |
|---|---|
| Auth & Onboarding | Signup, login, JWT issue/verify, preference survey |
| Meal Photo Service | Food identification, portion estimate, confirmation flow; **only** component sending meal photos to Gemini |
| Diet Plan Parser | PDF extraction, side-by-side review, plan activation; **only** component sending PDFs to Gemini |
| Nutrition Lookup | Sole caller of USDA FoodData Central; holds no tables of its own |
| Quick-Tap Service | Contextual tap-only questions and stored responses |
| Checklist & Log | Daily checklist instances, meal history, audit fields |

All five persisting components use the same ORM layer. Separate AI components satisfy NFR-11.

---

## 8. Technologies and tools

| Category | Choice | Justification |
|---|---|---|
| Frontend | React 18 + TypeScript, Vite | Component model suits upload-and-confirm; type-checked API contracts; tap-based control ecosystem |
| Backend | FastAPI (Python 3.11) | Native async for external AI calls; Pydantic validation; same language as AI/data libs |
| Database | PostgreSQL 16 | Relational integrity plan↔checklist; JSON columns for nutrition breakdowns |
| Object storage | Encrypted object storage on deployment platform | Binaries out of DB; encryption-at-rest via platform config |
| AI (vision + document) | Google Gemini API (multimodal) | One vendor/SDK/credential for both pipelines; accepts images and PDFs directly; structured-output mode returns parseable JSON |
| Nutrition DB | USDA FoodData Central | Authoritative values; avoids AI inventing numbers (FR-10) |
| Auth | Signed JWT, bcrypt | Standard, stateless |
| Version control | Git + GitHub | Issues track each work package against requirement IDs |
| Testing | pytest (backend), Vitest + React Testing Library (frontend), manual cases | Automated logic/rollback tests; manual confirmation-step UX |
| Deployment | Docker Compose on a managed cloud VM | One-command reproducible deployment; public demo URL |

Five core screens in the SPA (upload, review/confirm, checklist, history, dashboard – plus login/onboarding).

---

## 9. Testing approach

Formal Waterfall V&V phase after implementation baseline. Frozen requirements, defined test data, recorded expected results.

### Strategy by classification

| Classification | Coverage | Method | Exit criterion |
|---|---|---|---|
| Unit | Nutrition calc, portion mapping, checklist generation, validators, token utils | pytest/Vitest, mocks, boundary values | All critical logic tests pass |
| Integration | Frontend–API, auth–DB, vision–nutrition lookup, PDF parser–checklist, persistence after confirmation | Test DB, mocked/sandbox external APIs | Correct contracts, rollback, error propagation |
| System / E2E | Signup/login, photo→history, plan→checklist, deletion | Browser walkthroughs (Chrome, Firefox, Safari, Edge), seeded data | Each Must-have journey completes |
| AI accuracy & robustness | Food classification, portion heuristic, PDF extraction, confidence handling | Labelled meal-photo and PDF test set; clean and degraded inputs | Accuracy targets met; low-confidence surfaced, never silent |
| Performance | Meal identification, confirmed logging, PDF extraction, history search | Timed API runs, representative sizes | NFR-01–03, NFR-08 met |
| Security & privacy | Tokens, unauthorized endpoints, upload storage, delete account/data | Negative API tests, storage inspection | Unauthorized blocked; deleted data removed |
| Usability & accessibility | Confirmation screens, edit controls, quick-tap, errors, keyboard/touch | Task walkthroughs with timing | Core tasks understandable, correctable, within time targets |
| Regression | All Must-have flows after each fix | Automated suite + targeted manual retest | No reopened critical defects |
| Acceptance | All Must-have FRs, release-gate NFRs, deployment | Traceability matrix + signed test record | 100% Must-have coverage; no blocker |

**Test data:** ≥ 30 meal images (single- and multi-item), 15 diet-plan PDFs (text-based and scanned, clean and degraded), all manually labelled before execution. Record input ID, observed output, confidence, pass/fail, defect ref.

### Detailed test cases

| ID | Type | Req. | Scenario | Expected |
|---|---|---|---|---|
| UT-01 | Unit | FR-07, FR-10 | Portion-to-nutrition calculation with S/M/L multipliers, incl. zero/invalid boundaries | Calculated nutrients match formula and DB values; invalid rejected |
| UT-02 | Unit | FR-23, FR-24 | Daily checklist generation for two consecutive dates | Exactly one instance per day with expected slots, independent completion state |
| UT-03 | Unit | FR-03, FR-04 | Token validation with valid/expired/malformed tokens | Valid → identity; expired/malformed rejected |
| UT-04 | Unit | FR-06, NFR-05 | Confidence threshold handling | High-confidence pre-selected; low-confidence surfaced for explicit choice, never auto-accepted |
| IT-01 | Integration | FR-01–04, NFR-06 | Auth API + DB: create, login, protected call with/without token | Valid login persists and permits; missing/invalid → 401, no data |
| IT-02 | Integration | FR-05–11, NFR-04 | Meal pipeline + nutrition DB + persistence | Only corrected confirmed items stored; nutrients trace to DB; nothing before confirmation |
| IT-03 | Integration | FR-18–23, NFR-04 | PDF parser + checklist service | Confirmed rules, not raw extraction, create template; no active plan before confirmation |
| IT-04 | Integration | FR-20 | Scanned-PDF multimodal fallback | Missing text layer detected; Gemini multimodal used; result flagged lower-confidence |
| IT-05 | Integration | NFR-12 | Delete upload + derived data | Upload and derived data no longer accessible; history no longer exposes it |
| ST-01 | E2E | FR-01–11 | Complete meal-photo journey | Sign up, survey, upload, correct, confirm, history shows meal |
| ST-02 | E2E | FR-18–24 | Complete diet-plan journey | Upload, review, edit, confirm, tick today's slot; persists on refresh |
| AI-01 | AI accuracy | FR-06 | ≥ 30 labelled images, varied lighting/angles/cuisines | Target accuracy achieved; failures correctable |
| AI-02 | AI robustness | FR-06, FR-12, NFR-05 | Mixed plates 2–4 foods, visually similar foods | Editable separate candidates with confidence; no uncertain output as certain |
| AI-03 | AI robustness | FR-19–22 | PDFs with explicit restrictions (no dairy, nut allergy, low sodium) and quantified targets | All critical restrictions shown for review; uncertain rules clearly flagged |
| PF-01 | Performance | NFR-01 | 20 representative photo requests | ≤ 5 s |
| PF-02 | Performance | NFR-02 | Confirmation transaction incl. lookup + persistence | ≤ 1 s |
| PF-03 | Performance | NFR-03 | Two-page text plan end-to-end | ≤ 20 s |
| SC-01 | Security | NFR-06 | Every protected route without token, invalid token, other user's identifier | Rejected; no cross-user data |
| SC-02 | Security/Privacy | NFR-07 | Store uploads, inspect storage config | Encrypted at rest |
| US-01 | Usability | NFR-08 | ≥ 5 runs photo → confirmed single-item meal | Median ≤ 15 s; no unnecessary screens |
| US-02 | Usability | NFR-09, NFR-10 | All quick-tap types; unreadable PDF; failed AI service | Tap-only; clear error with recovery |
| RG-01 | Regression | All Must FRs | Post-fix smoke suite | Previously accepted flows still work |
| AT-01 | Acceptance | All Must FRs; NFR-01–10, 12, 14 | Final Phase 1 acceptance on release candidate | All Must-haves have passing evidence; no blocker |

### Requirement–test traceability

| Requirements | Focus | Covered by |
|---|---|---|
| FR-01–FR-04 | Auth and access | UT-03, IT-01, SC-01, ST-01 |
| FR-05–FR-11 | Meal photo recognition, correction, nutrition, logging | UT-01, UT-04, IT-02, ST-01, AI-01, AI-02, PF-01, PF-02, US-01 |
| FR-18–FR-19 | Diet-plan upload and structured extraction | IT-03, IT-04, ST-02, AI-03, PF-03 |
| FR-21–FR-24 | Plan review/edit/confirm and daily checklist | UT-02, IT-03, ST-02, AI-03 |
| FR-25 | Contextual quick-tap | US-02, ST-01 |
| NFR-01–NFR-03 | Performance | PF-01, PF-02, PF-03 |
| NFR-04–NFR-05 | Confirmation and AI confidence | IT-02, IT-03, AI-02, AI-03 |
| NFR-06–NFR-07 | Security and encrypted storage | IT-01, SC-01, SC-02 |
| NFR-08–NFR-10 | Usability and error clarity | US-01, US-02, ST-01, ST-02 |
| NFR-12, NFR-14 | Deletion and auditability | IT-05, IT-02, IT-03 |
| NFR-15 | Cross-browser | ST-01, ST-02 |

---

## 10. Key glossary terms

- **Confirmation-before-commit** – design rule: user must review/confirm AI-derived info before it is saved or activated.
- **Confidence score** – numeric indicator of model certainty; not a guarantee of correctness.
- **Plate-size heuristic** – small/medium/large user-assisted portion estimate instead of exact grams.
- **Checklist instance** – the set of diet-plan tasks generated for one specific day from the reusable template.
- **Diet-plan parser** – service converting PDF content into structured meal slots, targets and restrictions.
- **Food database** – structured nutrient source (USDA) used for calories/macros instead of generative guesses.
- **PDF text layer** – machine-readable text in a PDF; absent → scanned → needs multimodal/OCR path.
- **Service interface** – stable contract hiding an integration so the AI/OCR provider can be swapped.
- **Labelled test set** – inputs with known correct outputs used to evaluate model accuracy.
- **Work package (WP)** – scheduled unit of work with dates, scope, dependencies, requirement IDs.

---

## 11. References (as cited in the report)

Chotwanvirat et al. 2024 (Thai food dietary assessment, *Curr Dev Nutr*); Dalakleidi et al. 2022 (image-based food recognition review, *Adv Nutr*); Huang et al. 2019 (ICDAR receipt OCR); Liu et al. 2016 (DeepFood); Lo et al. 2020 (food classification & volume estimation review, *IEEE JBHI*); Mezgec & Koroušić Seljak 2017 (NutriNet, *Nutrients*); Romero-Tapiador et al. 2025 (vision-language models for dietary assessment, CVPRW); Royce 1970 (Waterfall); Shonkoff et al. 2023 (AI dietary assessment vs humans, *Ann Med*); Sommerville 2016 (*Software Engineering*, 10th ed.); Van Asbroeck & Matthys 2020 (food image recognition platforms, *JMIR Form Res*); Xu et al. 2020 (LayoutLM, KDD).
