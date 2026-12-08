"""Fakes and fixtures shared by the diet-plan tests (specs/NUTRI-13.md AC-11: the flow depends
only on the `GeminiClient` protocol; the PDFs are built by hand so no library is needed)."""

from app.integrations.gemini import (
    DietPlanExtraction,
    ExtractedItem,
    ExtractedRestriction,
    ExtractedSlot,
    ExtractedTarget,
    GeminiError,
)


def _pdf(page_contents: list[bytes]) -> bytes:
    """Minimal single-font PDF with one page per content stream and a correct xref table."""
    objects: list[bytes] = []
    n_pages = len(page_contents)
    # 1 catalog, 2 pages, 3 font, then (page, content) pairs
    kids = " ".join(f"{4 + 2 * i} 0 R" for i in range(n_pages))
    objects.append(b"<< /Type /Catalog /Pages 2 0 R >>")
    objects.append(f"<< /Type /Pages /Kids [{kids}] /Count {n_pages} >>".encode())
    objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    for i, content in enumerate(page_contents):
        content_obj = 5 + 2 * i
        objects.append(
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
            f"/Resources << /Font << /F1 3 0 R >> >> /Contents {content_obj} 0 R >>".encode()
        )
        objects.append(
            b"<< /Length "
            + str(len(content)).encode()
            + b" >>\nstream\n"
            + content
            + b"\nendstream"
        )
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for i, obj in enumerate(objects, start=1):
        offsets.append(len(out))
        out += f"{i} 0 obj\n".encode() + obj + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objects) + 1}\n".encode()
    out += b"0000000000 65535 f \n"
    for off in offsets:
        out += f"{off:010d} 00000 n \n".encode()
    out += (
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    )
    return bytes(out)


def _text_stream(lines: list[str]) -> bytes:
    body = "\n".join(f"({line}) Tj 0 -16 Td" for line in lines)
    return f"BT /F1 12 Tf 50 780 Td\n{body}\nET".encode()


def text_pdf(pages: list[list[str]]) -> bytes:
    """A PDF with a real text layer: one page per list of lines."""
    return _pdf([_text_stream(lines) for lines in pages])


def blank_pdf(n_pages: int = 1) -> bytes:
    """A PDF whose pages carry no text – what a scanned plan looks like to a text extractor."""
    return _pdf([b"0 0 m 100 100 l S"] * n_pages)


TWO_PAGE_PLAN = text_pdf(
    [
        [
            "Diet plan for Ana - prepared by J. Silva, dietitian",
            "Daily targets: 1800 kcal, protein 110 g, fibre 30 g",
            "Breakfast (7:30): oats 60 g with skimmed milk, 1 banana",
            "Mid-morning: 20 g almonds, green tea",
        ],
        [
            "Lunch (13:00): grilled chicken 150 g, brown rice 80 g, salad",
            "Dinner (19:30): baked fish, steamed vegetables",
            "Avoid: fried food, sugary drinks. Limit sodium. NUT ALLERGY - no peanuts.",
        ],
    ]
)

PLAN = DietPlanExtraction(
    meal_slots=[
        ExtractedSlot(
            name="Breakfast",
            time_hint="7:30",
            items=[
                ExtractedItem(text="oats 60 g with skimmed milk", confidence=0.95),
                ExtractedItem(text="1 banana", confidence=0.9),
            ],
            confidence=0.95,
        ),
        ExtractedSlot(
            name="Lunch",
            time_hint="13:00",
            items=[ExtractedItem(text="grilled chicken 150 g", confidence=0.7)],
            confidence=0.7,
        ),
    ],
    targets=[
        ExtractedTarget(name="calories", value=1800, unit="kcal", confidence=0.9),
        ExtractedTarget(name="protein", value=110, unit="g", confidence=0.65),
    ],
    restrictions=[
        ExtractedRestriction(text="no peanuts", kind="allergy", confidence=0.98),
        ExtractedRestriction(text="limit sodium", kind="limit", confidence=0.5),
    ],
)


class FakeGemini:
    def __init__(self, plan: DietPlanExtraction | None = None, error: Exception | None = None):
        self.plan = PLAN if plan is None else plan
        self.error = error
        self.calls: list[tuple[bytes, str]] = []

    async def identify_food(self, image: bytes, mime_type: str):
        raise NotImplementedError

    async def extract_diet_plan(self, document: bytes, mime_type: str) -> DietPlanExtraction:
        self.calls.append((document, mime_type))
        if self.error:
            raise self.error
        return self.plan.model_copy(deep=True)


def failing_gemini() -> FakeGemini:
    return FakeGemini(error=GeminiError("timeout"))
