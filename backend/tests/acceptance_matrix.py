"""The Phase 1 acceptance matrix (AT-01; specs/NUTRI-17.md AC-7 – AC-9).

Every Must-have requirement from CONTEXT.md §4.1, and the release-gate non-functional
requirements the report names for acceptance, mapped to the tests that provide the evidence.

This is data, not prose, for one reason: `test_acceptance_at01.py` asserts that every test
named here actually exists and that no requirement is left without evidence, and
`scripts/write_acceptance.py` generates `docs/ACCEPTANCE.md` from it. The traceability matrix
in the final report therefore cannot disagree with the test suite — there is only one copy.

`Status.CONDITIONAL` is used where the application meets a requirement but the end-to-end
result depends on something outside it. Marking those as passes would overstate the evidence;
marking them as failures would blame the project for a third party. Each carries its reason.
"""

import enum
from dataclasses import dataclass, field


class Status(enum.StrEnum):
    MET = "met"
    CONDITIONAL = "conditional"
    NOT_MET = "not met"


@dataclass(frozen=True)
class Requirement:
    id: str
    text: str
    status: Status
    # Test files (and optionally ::node ids) that evidence this requirement.
    evidence: tuple[str, ...]
    note: str = ""
    test_ids: tuple[str, ...] = field(default_factory=tuple)


AUTH = "tests/test_auth_api.py"
AUTH_SEC = "tests/test_auth_security.py"
SECURITY = "tests/test_security_routes.py"
MEAL_API = "tests/test_meal_photo_api.py"
MEAL_IT = "tests/test_meal_photo_it02.py"
MEAL_PORTION = "tests/test_meal_photo_portion.py"
MEAL_CONF = "tests/test_meal_photo_confidence.py"
PLAN_API = "tests/test_diet_plan_api.py"
PLAN_IT = "tests/test_diet_plan_it03.py"
PLAN_TEXT = "tests/test_diet_plan_pdf_text.py"
PLAN_CHECKLIST = "tests/test_diet_plan_checklist.py"
CHECKLIST = "tests/test_checklist_it06.py"
QUICKTAP = "tests/test_quick_tap_it07.py"
QUICKTAP_UT = "tests/test_quick_tap_catalogue.py"
HISTORY = "tests/test_history_it08.py"
SUMMARY = "tests/test_checklist_summary.py"
DELETION = "tests/test_deletion_it05.py"
ENCRYPTION = "tests/test_storage_encryption.py"
PERFORMANCE = "tests/test_performance.py"
ERRORS = "tests/test_error_messages.py"
SCHEMA = "tests/test_schema.py"
MIGRATIONS = "tests/test_migrations.py"
COMPONENTS = "tests/test_components.py"
DEPLOY = "tests/test_deployment_config.py"

E2E_MEAL = "e2e/tests/st01-meal-photo-journey.spec.ts"
E2E_PLAN = "e2e/tests/st02-diet-plan-journey.spec.ts"
E2E_TIMING = "e2e/tests/us01-timing.spec.ts"
EVAL = "evaluation/FINDINGS.md"


FUNCTIONAL: tuple[Requirement, ...] = (
    Requirement(
        "FR-01",
        "Users create an account and log in",
        Status.MET,
        (AUTH, E2E_MEAL),
        test_ids=("IT-01", "ST-01"),
    ),
    Requirement(
        "FR-02",
        "New users complete a short quick-tap onboarding survey",
        Status.MET,
        (AUTH, E2E_MEAL),
        test_ids=("IT-01", "ST-01"),
    ),
    Requirement(
        "FR-03",
        "Signed session token issued on successful login",
        Status.MET,
        (AUTH_SEC, AUTH),
        test_ids=("UT-03", "IT-01"),
    ),
    Requirement(
        "FR-04",
        "Requests with missing/invalid/expired tokens are rejected",
        Status.MET,
        (AUTH_SEC, SECURITY),
        test_ids=("UT-03", "SC-01"),
    ),
    Requirement(
        "FR-05",
        "User uploads a meal photo from camera or file picker",
        Status.MET,
        (MEAL_API, E2E_MEAL),
        test_ids=("IT-02", "ST-01"),
    ),
    Requirement(
        "FR-06",
        "System identifies food items in the photo via a vision model",
        Status.MET,
        (MEAL_API, MEAL_IT, EVAL),
        note=(
            "Measured on 2026-12-08: 96 of 104 labelled foods (92.3%) identified across 41 "
            "photos. The report sets no numeric target (evaluation/FINDINGS.md)."
        ),
        test_ids=("IT-02", "ST-01", "AI-01", "AI-02"),
    ),
    Requirement(
        "FR-07",
        "System estimates portion size using a plate-size heuristic",
        Status.MET,
        (MEAL_PORTION, MEAL_IT),
        test_ids=("UT-01", "IT-02"),
    ),
    Requirement(
        "FR-08",
        "Detected items and portions shown for confirmation before logging",
        Status.MET,
        (MEAL_IT, E2E_MEAL),
        test_ids=("IT-02", "ST-01"),
    ),
    Requirement(
        "FR-09",
        "User can correct a misidentified item or adjust a portion via tap controls",
        Status.MET,
        (MEAL_IT, E2E_MEAL),
        test_ids=("IT-02", "ST-01"),
    ),
    Requirement(
        "FR-10",
        "Nutrition values computed from a trusted food database, not invented by the AI",
        Status.MET,
        (MEAL_IT, SUMMARY, E2E_MEAL),
        note=(
            "Every stored item carries its food_db_ref or no nutrition at all; the dashboard "
            "only sums what was stored."
        ),
        test_ids=("IT-02", "UT-06", "ST-01"),
    ),
    Requirement(
        "FR-11",
        "Confirmed meal saved to meal history with timestamp",
        Status.MET,
        (MEAL_IT, HISTORY, E2E_MEAL),
        test_ids=("IT-02", "IT-08", "ST-01"),
    ),
    Requirement(
        "FR-18",
        "User uploads a diet-plan PDF from a nutritionist",
        Status.MET,
        (PLAN_API, E2E_PLAN),
        test_ids=("IT-03", "ST-02"),
    ),
    Requirement(
        "FR-19",
        "System extracts structured targets and restrictions from PDF text",
        Status.MET,
        (PLAN_IT, PLAN_TEXT, EVAL),
        note=(
            "Measured on 15 labelled plans: 100% of meal slots and 100% of restrictions "
            "recovered, including every allergy (evaluation/FINDINGS.md)."
        ),
        test_ids=("IT-03", "AI-03"),
    ),
    Requirement(
        "FR-21",
        "Extracted plan shown for side-by-side review before activation",
        Status.MET,
        (PLAN_IT, E2E_PLAN),
        test_ids=("IT-03", "ST-02"),
    ),
    Requirement(
        "FR-22",
        "User can edit any extracted rule before confirming",
        Status.MET,
        (PLAN_IT, E2E_PLAN),
        test_ids=("IT-03", "ST-02"),
    ),
    Requirement(
        "FR-23",
        "On confirmation, plan converted into a recurring daily checklist template",
        Status.MET,
        (PLAN_CHECKLIST, CHECKLIST, E2E_PLAN),
        test_ids=("UT-02", "IT-03", "IT-06", "ST-02"),
    ),
    Requirement(
        "FR-24",
        "User taps to mark each checklist slot done for the day",
        Status.MET,
        (CHECKLIST, E2E_PLAN),
        test_ids=("IT-06", "ST-02"),
    ),
    Requirement(
        "FR-25",
        "System asks a single quick-tap question at contextually relevant moments",
        Status.MET,
        (QUICKTAP, QUICKTAP_UT, E2E_MEAL),
        note=(
            "One question per triggering event. The `day_start` trigger is implemented in the "
            "API but not yet wired into the SPA (evaluation/usability/quick-tap-review.md)."
        ),
        test_ids=("UT-05", "IT-07", "ST-01"),
    ),
)


NON_FUNCTIONAL: tuple[Requirement, ...] = (
    Requirement(
        "NFR-01",
        "Meal photo returns identification results within 5 s under normal load",
        Status.NOT_MET,
        (PERFORMANCE, EVAL),
        note=(
            "Measured on 2026-12-08: median 6.0 s, worst 37.2 s, with 16 of 41 photos within "
            "5 s. Gemini was busy (one further photo got a 503), and the API's own overhead is "
            "well under 1 s (PF-01)."
        ),
        test_ids=("PF-01", "AI-01"),
    ),
    Requirement(
        "NFR-02",
        "Confirmed meal logging completes within 1 s",
        Status.MET,
        (PERFORMANCE,),
        note="Asserted as written; this budget is entirely the application's.",
        test_ids=("PF-02",),
    ),
    Requirement(
        "NFR-03",
        "Diet-plan PDF extraction completes within 20 s for a typical two-page text plan",
        Status.CONDITIONAL,
        (PERFORMANCE, EVAL),
        note=(
            "Depends on Gemini's load. Over the same 15 plans: median 3.9 s, worst 14.2 s on "
            "2026-12-07 (all within 20 s), but median 30.2 s, worst 56.8 s on 2026-09-22, when "
            "the API was degraded. The application contributes about 1 s. The test plans are "
            "one page, so a two-page plan is still unmeasured (evaluation/FINDINGS.md finding 4)."
        ),
        test_ids=("PF-03", "AI-03"),
    ),
    Requirement(
        "NFR-04",
        "No meal or plan saved without explicit user confirmation",
        Status.MET,
        (MEAL_IT, PLAN_IT, E2E_PLAN),
        test_ids=("IT-02", "IT-03", "ST-02"),
    ),
    Requirement(
        "NFR-05",
        "Every AI-derived value carries a visible confidence indicator",
        Status.CONDITIONAL,
        (MEAL_CONF, PLAN_IT, EVAL),
        note=(
            "The indicator is present on every AI-derived value and shown in the UI. Whether "
            "it predicts correctness is doubtful: wrong answers in the photo run were rated high, "
            "such as an omelette called a fried egg at 0.95 (evaluation/FINDINGS.md)."
        ),
        test_ids=("UT-04", "IT-03", "AI-03"),
    ),
    Requirement(
        "NFR-06",
        "All endpoints except login/signup require a valid session token",
        Status.MET,
        (SECURITY, DEPLOY),
        note=(
            "SC-01 is parametrised over the OpenAPI schema, so a route added later is covered "
            "without anyone remembering to add it."
        ),
        test_ids=("SC-01", "IT-01"),
    ),
    Requirement(
        "NFR-07",
        "Uploaded meal photos and PDFs encrypted at rest",
        Status.MET,
        (ENCRYPTION, DEPLOY),
        note=(
            "Encrypted with Fernet when a key is configured; the production stack refuses to "
            "start without one, and the local default warns at startup."
        ),
        test_ids=("SC-02",),
    ),
    Requirement(
        "NFR-08",
        "Meal logged from photo upload to confirmed entry in ≤ 15 s",
        Status.CONDITIONAL,
        (E2E_TIMING, EVAL),
        note=(
            "The interface takes 4 taps and a median 0.14 s across three browsers, leaving "
            "essentially the whole budget for the model, whose median is 6.0 s. But 6 of 41 "
            "photos took the model alone more than 15 s."
        ),
        test_ids=("US-01",),
    ),
    Requirement(
        "NFR-09",
        "Quick-tap questions never require typed input",
        Status.MET,
        (QUICKTAP_UT, QUICKTAP),
        note=(
            "True by construction: a question is a prompt and a list of options, with nowhere "
            "to put typed input (evaluation/usability/quick-tap-review.md)."
        ),
        test_ids=("UT-05", "IT-07", "US-02"),
    ),
    Requirement(
        "NFR-10",
        "Errors are clear and human-readable",
        Status.MET,
        (ERRORS,),
        note=(
            "All 16 user-facing error paths reviewed and pinned by tests. One gap recorded: "
            "there is no partial-failure message of the kind NFR-10's own example gives "
            "(evaluation/usability/error-messages.md)."
        ),
        test_ids=("US-02",),
    ),
    Requirement(
        "NFR-12",
        "Users can delete any uploaded photo/PDF and its derived data",
        Status.MET,
        (DELETION,),
        test_ids=("IT-05",),
    ),
    Requirement(
        "NFR-14",
        "Every logged meal and checklist confirmation records the acting user and a timestamp",
        Status.MET,
        (SCHEMA, MEAL_IT, CHECKLIST),
        test_ids=("IT-02", "IT-03", "IT-06"),
    ),
)


SUPPORTING: tuple[Requirement, ...] = (
    Requirement(
        "NFR-11",
        "Vision and document-extraction integrations isolated behind service interfaces",
        Status.MET,
        (COMPONENTS,),
        note="Asserted structurally: the vendor SDK is importable from one module only.",
    ),
    Requirement(
        "NFR-13",
        "Database schema managed with versioned migrations",
        Status.MET,
        (SCHEMA, MIGRATIONS),
        note="Plus a single linear head, so a deployment's `upgrade head` is never ambiguous.",
    ),
    Requirement(
        "NFR-15",
        "Works without feature loss in current Chrome, Firefox, Safari, Edge",
        Status.MET,
        (E2E_MEAL, E2E_PLAN),
        note="Chromium, Firefox and WebKit. Edge is covered as Chromium, the engine it ships.",
        test_ids=("ST-01", "ST-02"),
    ),
)


ALL = FUNCTIONAL + NON_FUNCTIONAL + SUPPORTING

# Must-have FRs from CONTEXT.md §4.1. FR-12 is Could, FR-13–FR-17 and FR-F1–F4 are Won't,
# FR-20 is Could, FR-26–FR-28 are Should/Could — none of them gate acceptance.
MUST_HAVE_FRS = (
    "FR-01, FR-02, FR-03, FR-04, FR-05, FR-06, FR-07, FR-08, FR-09, FR-10, FR-11, "
    "FR-18, FR-19, FR-21, FR-22, FR-23, FR-24, FR-25"
).split(", ")

# NFRs the report names for the acceptance gate (CONTEXT.md §9, AT-01).
RELEASE_GATE_NFRS = [
    "NFR-01",
    "NFR-02",
    "NFR-03",
    "NFR-04",
    "NFR-05",
    "NFR-06",
    "NFR-07",
    "NFR-08",
    "NFR-09",
    "NFR-10",
    "NFR-12",
    "NFR-14",
]
