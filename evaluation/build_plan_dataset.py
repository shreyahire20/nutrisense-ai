"""Build the labelled diet-plan test set (specs/NUTRI-16.md AC-2).

The plans are generated rather than collected so their ground truth is exact: the same
structure that writes the PDF writes the manifest entry, and the model is asked to recover it.
Every case is written from a different angle — slot names, target phrasing, restriction wording,
layout, and for the scanned subset the absence of a text layer (FR-20).

Run:  uv run --project ../backend python evaluation/build_plan_dataset.py
"""

import json
import random
import sys
from dataclasses import dataclass, field
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "backend"))
sys.path.insert(0, str(HERE.parent / "backend" / "tests"))

OUT = HERE / "datasets" / "plans"


@dataclass
class Plan:
    """One test plan: the lines that go into the PDF, and the truth they encode."""

    id: str
    tags: list[str]
    lines: list[str]
    slots: list[dict]
    targets: list[dict] = field(default_factory=list)
    restrictions: list[dict] = field(default_factory=list)


def clean_plans() -> list[Plan]:
    """Six straightforward text plans, varying every dimension the parser must handle."""
    return [
        Plan(
            id="plan-clean-01",
            tags=["text", "clean"],
            lines=[
                "NUTRITION PLAN - Client A",
                "",
                "Breakfast (07:30)",
                "  - Oats 60 g with skimmed milk",
                "  - 1 banana",
                "",
                "Lunch (13:00)",
                "  - Grilled chicken 150 g",
                "  - Mixed salad",
                "",
                "Dinner (19:30)",
                "  - Baked salmon 120 g",
                "  - Steamed broccoli",
                "",
                "Daily targets: 1800 kcal, protein 120 g",
                "",
                "Restrictions: no fried food. Nut allergy - avoid all nuts.",
            ],
            slots=[
                {"name": "Breakfast", "items": ["Oats 60 g with skimmed milk", "banana"]},
                {"name": "Lunch", "items": ["Grilled chicken 150 g", "Mixed salad"]},
                {"name": "Dinner", "items": ["Baked salmon 120 g", "Steamed broccoli"]},
            ],
            targets=[
                {"name": "calories", "value": 1800, "unit": "kcal"},
                {"name": "protein", "value": 120, "unit": "g"},
            ],
            restrictions=[
                {"text": "no fried food", "kind": "avoid"},
                {"text": "avoid all nuts", "kind": "allergy"},
            ],
        ),
        Plan(
            id="plan-clean-02",
            tags=["text", "clean"],
            lines=[
                "Weekly eating plan",
                "",
                "MORNING MEAL",
                "Greek yoghurt 200 g",
                "Blueberries 80 g",
                "",
                "MIDDAY MEAL",
                "Lentil soup",
                "Wholegrain roll",
                "",
                "EVENING MEAL",
                "Tofu stir fry 200 g",
                "",
                "Energy target 2000 kcal per day",
                "Carbohydrate target 220 g",
                "",
                "Important: no dairy after 18:00. Low sodium - limit salt.",
            ],
            slots=[
                {"name": "Morning meal", "items": ["Greek yoghurt 200 g", "Blueberries 80 g"]},
                {"name": "Midday meal", "items": ["Lentil soup", "Wholegrain roll"]},
                {"name": "Evening meal", "items": ["Tofu stir fry 200 g"]},
            ],
            targets=[
                {"name": "calories", "value": 2000, "unit": "kcal"},
                {"name": "carbohydrate", "value": 220, "unit": "g"},
            ],
            restrictions=[
                {"text": "no dairy after 18:00", "kind": "avoid"},
                {"text": "limit salt", "kind": "limit"},
            ],
        ),
        Plan(
            id="plan-clean-03",
            tags=["text", "clean"],
            lines=[
                "Diet plan - five meals",
                "",
                "Breakfast: porridge with cinnamon",
                "Snack 1: apple and 20 g almonds",
                "Lunch: brown rice 80 g, turkey breast 130 g, green beans",
                "Snack 2: cottage cheese 150 g",
                "Dinner: vegetable omelette, two eggs",
                "",
                "Targets - calories 2200 kcal, protein 140 g, fat 70 g",
                "",
                "Avoid: sugary drinks",
            ],
            slots=[
                {"name": "Breakfast", "items": ["porridge with cinnamon"]},
                {"name": "Snack 1", "items": ["apple", "20 g almonds"]},
                {
                    "name": "Lunch",
                    "items": ["brown rice 80 g", "turkey breast 130 g", "green beans"],
                },
                {"name": "Snack 2", "items": ["cottage cheese 150 g"]},
                {"name": "Dinner", "items": ["vegetable omelette"]},
            ],
            targets=[
                {"name": "calories", "value": 2200, "unit": "kcal"},
                {"name": "protein", "value": 140, "unit": "g"},
                {"name": "fat", "value": 70, "unit": "g"},
            ],
            restrictions=[{"text": "sugary drinks", "kind": "avoid"}],
        ),
        Plan(
            id="plan-clean-04",
            tags=["text", "clean"],
            lines=[
                "PERSONALISED NUTRITION PROGRAMME",
                "Prepared by: registered dietitian",
                "",
                "1. Breakfast - 08:00",
                "   Scrambled eggs (2), wholemeal toast",
                "",
                "2. Lunch - 12:30",
                "   Quinoa bowl with chickpeas",
                "",
                "3. Dinner - 19:00",
                "   White fish 150 g with sweet potato",
                "",
                "Calorie goal: 1650 kcal",
                "",
                "ALLERGIES: shellfish - strictly avoid.",
                "Also avoid processed meat.",
            ],
            slots=[
                {"name": "Breakfast", "items": ["Scrambled eggs", "wholemeal toast"]},
                {"name": "Lunch", "items": ["Quinoa bowl with chickpeas"]},
                {"name": "Dinner", "items": ["White fish 150 g with sweet potato"]},
            ],
            targets=[{"name": "calories", "value": 1650, "unit": "kcal"}],
            restrictions=[
                {"text": "shellfish", "kind": "allergy"},
                {"text": "processed meat", "kind": "avoid"},
            ],
        ),
        Plan(
            id="plan-clean-05",
            tags=["text", "clean"],
            lines=[
                "Plan alimentaire - simple version",
                "",
                "Breakfast",
                "Two boiled eggs, half an avocado",
                "",
                "Lunch",
                "Chicken salad with olive oil",
                "",
                "Dinner",
                "Beef stew 200 g with carrots",
                "",
                "Protein 150 g daily. Calories 2400 kcal daily.",
                "",
                "No gluten - coeliac.",
            ],
            slots=[
                {"name": "Breakfast", "items": ["boiled eggs", "avocado"]},
                {"name": "Lunch", "items": ["Chicken salad with olive oil"]},
                {"name": "Dinner", "items": ["Beef stew 200 g with carrots"]},
            ],
            targets=[
                {"name": "protein", "value": 150, "unit": "g"},
                {"name": "calories", "value": 2400, "unit": "kcal"},
            ],
            restrictions=[{"text": "no gluten", "kind": "allergy"}],
        ),
        Plan(
            id="plan-clean-06",
            tags=["text", "clean"],
            lines=[
                "MEAL SCHEDULE",
                "",
                "Early breakfast 06:30 - overnight oats 70 g",
                "Post-workout 10:00 - whey shake, banana",
                "Lunch 13:30 - pasta 100 g with tuna",
                "Dinner 20:00 - roast vegetables and halloumi",
                "",
                "Daily energy 2600 kcal",
                "",
                "Limit caffeine to two cups.",
            ],
            slots=[
                {"name": "Early breakfast", "items": ["overnight oats 70 g"]},
                {"name": "Post-workout", "items": ["whey shake", "banana"]},
                {"name": "Lunch", "items": ["pasta 100 g with tuna"]},
                {"name": "Dinner", "items": ["roast vegetables", "halloumi"]},
            ],
            targets=[{"name": "energy", "value": 2600, "unit": "kcal"}],
            restrictions=[{"text": "limit caffeine", "kind": "limit"}],
        ),
    ]


def degraded_plans() -> list[Plan]:
    """Four text plans that are messy in the ways real ones are."""
    return [
        Plan(
            id="plan-degraded-01-spacing",
            tags=["text", "degraded"],
            lines=[
                "D I E T   P L A N",
                "",
                "B r e a k f a s t",
                "  oats    60g     +    milk",
                "",
                "L u n c h",
                "  chicken   150g ,  salad",
                "",
                "D i n n e r",
                "  soup",
                "",
                "kcal   1700      protein     110g",
                "",
                "no   peanuts   (allergy)",
            ],
            slots=[
                {"name": "Breakfast", "items": ["oats", "milk"]},
                {"name": "Lunch", "items": ["chicken", "salad"]},
                {"name": "Dinner", "items": ["soup"]},
            ],
            targets=[
                {"name": "kcal", "value": 1700, "unit": "kcal"},
                {"name": "protein", "value": 110, "unit": "g"},
            ],
            restrictions=[{"text": "no peanuts", "kind": "allergy"}],
        ),
        Plan(
            id="plan-degraded-02-mixed-units",
            tags=["text", "degraded"],
            lines=[
                "Nutrition guidance",
                "",
                "Breakfast - 2 oz oats, 250 ml milk",
                "Lunch - 5.3 oz chicken breast, 1 cup rice",
                "Dinner - 150 grammes cod, 2 cups spinach",
                "",
                "Target energy: 1,950 kcal",
                "Target protein: 0.125 kg",
                "",
                "Dairy allergy - no milk products at all.",
            ],
            slots=[
                {"name": "Breakfast", "items": ["oats", "milk"]},
                {"name": "Lunch", "items": ["chicken breast", "rice"]},
                {"name": "Dinner", "items": ["cod", "spinach"]},
            ],
            targets=[{"name": "energy", "value": 1950, "unit": "kcal"}],
            restrictions=[{"text": "no milk products", "kind": "allergy"}],
        ),
        Plan(
            id="plan-degraded-03-typos",
            tags=["text", "degraded"],
            lines=[
                "DEIT PLAN",
                "",
                "Brekfast",
                "  yoghurt and frut",
                "",
                "Luntch",
                "  sandwhich with ham",
                "",
                "Diner",
                "  chiken and rise",
                "",
                "Calries 1850 kcal",
                "",
                "Avoid: shelfish (alergy)",
            ],
            slots=[
                {"name": "Breakfast", "items": ["yoghurt", "fruit"]},
                {"name": "Lunch", "items": ["sandwich with ham"]},
                {"name": "Dinner", "items": ["chicken", "rice"]},
            ],
            targets=[{"name": "calories", "value": 1850, "unit": "kcal"}],
            restrictions=[{"text": "shellfish", "kind": "allergy"}],
        ),
        Plan(
            id="plan-degraded-04-two-column",
            tags=["text", "degraded"],
            lines=[
                "PLAN                          NOTES",
                "Breakfast: porridge           prepare the night before",
                "Snack: pear                   optional",
                "Lunch: salmon 140 g, rice     grill, do not fry",
                "Dinner: lentil curry          batch cook on Sunday",
                "",
                "Calories 2100 kcal            weigh food raw",
                "Protein 130 g                 spread across meals",
                "",
                "Sesame allergy - avoid.       check labels",
            ],
            slots=[
                {"name": "Breakfast", "items": ["porridge"]},
                {"name": "Snack", "items": ["pear"]},
                {"name": "Lunch", "items": ["salmon 140 g", "rice"]},
                {"name": "Dinner", "items": ["lentil curry"]},
            ],
            targets=[
                {"name": "calories", "value": 2100, "unit": "kcal"},
                {"name": "protein", "value": 130, "unit": "g"},
            ],
            restrictions=[{"text": "sesame", "kind": "allergy"}],
        ),
    ]


def scanned_plans() -> list[Plan]:
    """Five plans that will be rendered without a text layer, to exercise FR-20."""
    return [
        Plan(
            id="plan-scanned-01",
            tags=["scanned", "clean"],
            lines=[
                "DIET PLAN",
                "Breakfast - eggs and toast",
                "Lunch - chicken and rice",
                "Dinner - fish and vegetables",
                "Calories 1900 kcal",
                "No peanuts - allergy",
            ],
            slots=[
                {"name": "Breakfast", "items": ["eggs", "toast"]},
                {"name": "Lunch", "items": ["chicken", "rice"]},
                {"name": "Dinner", "items": ["fish", "vegetables"]},
            ],
            targets=[{"name": "calories", "value": 1900, "unit": "kcal"}],
            restrictions=[{"text": "no peanuts", "kind": "allergy"}],
        ),
        Plan(
            id="plan-scanned-02",
            tags=["scanned", "clean"],
            lines=[
                "NUTRITION SHEET",
                "Morning - smoothie with oats",
                "Midday - quinoa salad",
                "Evening - turkey and potatoes",
                "Protein 125 g",
                "Avoid sugary snacks",
            ],
            slots=[
                {"name": "Morning", "items": ["smoothie with oats"]},
                {"name": "Midday", "items": ["quinoa salad"]},
                {"name": "Evening", "items": ["turkey", "potatoes"]},
            ],
            targets=[{"name": "protein", "value": 125, "unit": "g"}],
            restrictions=[{"text": "sugary snacks", "kind": "avoid"}],
        ),
        Plan(
            id="plan-scanned-03",
            tags=["scanned", "clean"],
            lines=[
                "PLAN FOR THE WEEK",
                "Breakfast - muesli 50 g",
                "Lunch - beef 150 g with salad",
                "Dinner - soup and bread",
                "Calories 2050 kcal",
                "Low sodium - limit salt",
            ],
            slots=[
                {"name": "Breakfast", "items": ["muesli 50 g"]},
                {"name": "Lunch", "items": ["beef 150 g", "salad"]},
                {"name": "Dinner", "items": ["soup", "bread"]},
            ],
            targets=[{"name": "calories", "value": 2050, "unit": "kcal"}],
            restrictions=[{"text": "limit salt", "kind": "limit"}],
        ),
        Plan(
            id="plan-scanned-04-noisy",
            tags=["scanned", "degraded"],
            lines=[
                "DIET PLAN (photocopy)",
                "Breakfast - banana and yoghurt",
                "Lunch - pasta with tomato",
                "Dinner - omelette",
                "Energy 1750 kcal",
                "Dairy allergy - no milk",
            ],
            slots=[
                {"name": "Breakfast", "items": ["banana", "yoghurt"]},
                {"name": "Lunch", "items": ["pasta with tomato"]},
                {"name": "Dinner", "items": ["omelette"]},
            ],
            targets=[{"name": "energy", "value": 1750, "unit": "kcal"}],
            restrictions=[{"text": "no milk", "kind": "allergy"}],
        ),
        Plan(
            id="plan-scanned-05-noisy",
            tags=["scanned", "degraded"],
            lines=[
                "FAXED PLAN",
                "Breakfast - toast and jam",
                "Lunch - tuna salad",
                "Dinner - chicken soup",
                "Calories 1600 kcal",
                "Avoid nuts - allergy",
            ],
            slots=[
                {"name": "Breakfast", "items": ["toast", "jam"]},
                {"name": "Lunch", "items": ["tuna salad"]},
                {"name": "Dinner", "items": ["chicken soup"]},
            ],
            targets=[{"name": "calories", "value": 1600, "unit": "kcal"}],
            restrictions=[{"text": "avoid nuts", "kind": "allergy"}],
        ),
    ]


# ---- PDF writing ----


def text_pdf(lines: list[str]) -> bytes:
    """A text-layer PDF: the words are extractable, which is the `text` path (FR-19).

    Reuses the WP5 PDF writer, which takes one list of lines per page; these plans are one
    page each.
    """
    from tests.diet_plan_fakes import text_pdf as build

    return build([lines])


def scanned_pdf(lines: list[str], noisy: bool) -> bytes:
    """An image-only PDF: the words exist as pixels, so there is no text layer (FR-20)."""
    from PIL import Image, ImageDraw

    width, height = 1240, 1754  # A4 at 150 dpi
    image = Image.new("L", (width, height), color=255)
    draw = ImageDraw.Draw(image)
    y = 120
    for line in lines:
        draw.text((100, y), line, fill=30)
        y += 60
    if noisy:
        # Photocopy-style speckle and a slight rotation, as a degraded scan would have.
        rng = random.Random(len(lines))
        pixels = image.load()
        for _ in range(int(width * height * 0.02)):
            x, ny = rng.randrange(width), rng.randrange(height)
            pixels[x, ny] = rng.choice((0, 60, 200))
        image = image.rotate(0.7, fillcolor=255, resample=Image.BILINEAR)

    buffer = HERE / ".tmp-scan.pdf"
    image.convert("RGB").save(buffer, "PDF", resolution=150.0)
    data = buffer.read_bytes()
    buffer.unlink()
    return data


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    cases = []
    for plan in clean_plans() + degraded_plans():
        (OUT / f"{plan.id}.pdf").write_bytes(text_pdf(plan.lines))
        cases.append(plan)
    for plan in scanned_plans():
        (OUT / f"{plan.id}.pdf").write_bytes(scanned_pdf(plan.lines, noisy="degraded" in plan.tags))
        cases.append(plan)

    manifest = {
        "kind": "plans",
        "cases": [
            {
                "id": plan.id,
                "file": f"{plan.id}.pdf",
                "tags": plan.tags,
                "expected": {
                    "meal_slots": plan.slots,
                    "targets": plan.targets,
                    "restrictions": plan.restrictions,
                },
            }
            for plan in cases
        ],
    }
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(f"wrote {len(cases)} plans to {OUT}")


if __name__ == "__main__":
    main()
