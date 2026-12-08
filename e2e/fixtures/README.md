# E2E fixtures

| File | What it is | What it's for |
|---|---|---|
| `meal.jpg` | A 163-byte blank JPEG | Exercising the upload path in ST-01/US-01, where Gemini is stubbed and the image content is irrelevant. Against the **live** API it correctly yields "We couldn't find any food in this photo." |
| `meal-plate.jpg` | A **rendered illustration** of chicken, broccoli and rice — drawn with PIL, not photographed | Driving the UI by hand against the live API, so the happy path can be demonstrated end to end. |
| `plan.pdf` | A generated two-page text diet plan | ST-02's upload. |

> **`meal-plate.jpg` is not accuracy test data and must never be used as such.** It is a
> drawing, so the model recognising it says nothing about how the app performs on photographs
> of real food. Measuring that is AI-01/AI-02, which needs real photographs — see
> `evaluation/datasets/meals/README.md`.
