# NutriSense AI — user guide

NutriSense AI is a food diary you mostly don't type into. You photograph meals and it works out
what's on the plate; you upload your nutritionist's PDF once and it becomes a checklist you tick
each day.

It works in any current browser — Chrome, Firefox, Safari or Edge — on a phone or a computer.

---

## Getting started

### Create your account

Open the app and choose **New here? Create an account**. You need an email address and a
password of at least 8 characters. A name is optional.

If you already have an account, use **Already have an account? Log in**. If the email or
password is wrong you'll be told so — for your security the app won't say which of the two it
was.

### Tell it about you

The first time you log in you'll be asked about dietary restrictions and goals. Every answer is
a button: tap what applies, tap again to unselect, and skip anything you'd rather not answer.
Then tap **Continue**. Nothing here is permanent — it shapes suggestions, not rules.

---

## Logging a meal from a photo

From the home screen, tap **Log a meal from a photo**.

### 1. Take or choose a photo

Tap **Take or choose a photo**. On a phone this offers your camera; on a computer, a file
picker. Photograph the plate from above with the food clearly visible. JPEG, PNG and WebP work,
up to 10 MB.

### 2. Check what it found

You'll get one row per food the app thinks it sees. This is the important screen, and nothing
has been saved yet.

- **Confidence is shown on every item.** An item the app is unsure about is marked *low
  confidence* and is **not** included until you tap it. That's deliberate: the app would rather
  ask than quietly log the wrong thing.
- **Wrong food?** Under an item you'll see alternatives — tap the right one and it swaps. The
  old name stays available, so you can tap back if you change your mind.
- **Portion size** is Small, Medium or Large. Medium is one standard serving, Small is about
  three-quarters, Large about one and a half. Tap to change it.
- **Not on the plate at all?** Tap **Remove**.

### 3. Confirm

Tap **Confirm meal**. *Now* it's saved, with the time, and you'll see the calories and macros.

Those numbers come from the USDA food database, looked up from the food name you confirmed —
they're not guessed by the AI. If a food isn't in the database, the meal is still logged, just
without nutrition values. The app won't make a number up.

### 4. One quick question

After a meal you may get a single question — "How full do you feel now?" — answered by tapping
one of three buttons. There's never a text box, you're only asked once per meal, and you can
ignore it entirely.

---

## Turning a diet plan into a daily checklist

If a nutritionist has given you a PDF, you only have to read it once.

From the home screen, tap **Upload a diet plan**, then **Choose your diet plan (PDF)**.

### Check what it read

You'll see the plan laid out next to what the app extracted:

- **Meal slots** — each with a name, a time and its foods.
- **Targets** — calories, protein and so on.
- **Restrictions** — things to avoid or limit, with allergies marked.

**Read this screen properly, especially the restrictions.** Everything on it is editable: change
any wording, fix a number, add something it missed, remove something it invented. What you
confirm is what gets saved — never the raw extraction.

If your PDF is a scan or a photo rather than a text document, you'll see a note saying so and
asking you to check every rule carefully. Scanned documents are read from the image, and that is
less reliable — in testing, a noisy scan once returned a daily calorie target of 1800 where the
plan said 1600. This screen is what catches that.

### Confirm

Tap **Confirm plan**. It becomes your active plan, and its meal slots become a checklist that
regenerates every day.

Uploading a new plan later replaces the active one; the old plan stays in your history until
you delete it.

---

## Your daily checklist

From the home screen, tap **Today's checklist**.

Each meal slot from your plan is a button. Tap one to mark it done; tap again to undo. The count
at the top shows your progress.

Today's ticks are today's — tomorrow starts fresh, and yesterday keeps whatever you marked.

---

## Meal history

Tap **Meal history**. It shows the meals you logged on the selected date, most recent first,
with the time, the foods and the calories. Change the date to look at another day.

Only confirmed meals appear. A photo you analysed but never confirmed was never saved.

---

## Your nutrition dashboard

Tap **Nutrition dashboard** for the calories and macros you've logged.

- **Today** — the day's totals.
- **This week** — Monday to Sunday, with a per-day breakdown.

These are the sum of the meals you logged, nothing more. A meal with no nutrition values is
counted as a meal but adds nothing to the totals, so the meal count and calorie total can
legitimately disagree.

---

## Deleting things

You can delete any meal or diet plan you've uploaded. Deleting removes the row, the photo or
PDF itself, and everything derived from it — for a meal, its food items and any question you
answered about it; for a plan, its checklist history. It doesn't go to a bin; it's gone.

---

## Things worth knowing

**The AI is a starting point, not an authority.** It's there to save you typing. Every screen
that shows you something the AI produced also lets you change it, and nothing is saved until you
say so. If something looks wrong, it probably is — fix it before confirming.

**Confidence isn't a guarantee.** A high-confidence item can still be wrong. Treat it as "how
sure the model is", not "how correct it is".

**Allergies deserve a second look.** The app extracts restrictions from your plan and shows them
for review specifically so that a misread allergy can't reach your checklist silently. Please
read them.

**Analysing a photo or a PDF takes a while.** The app waits on an external AI service, which can
take anything from a few seconds to about a minute depending on how busy it is. If it times out
you'll be told, and you can try again.

**Your uploads are encrypted where they're stored.** Photos and PDFs are encrypted at rest.

---

## When something goes wrong

| What you see | What it means |
|---|---|
| "We can only read JPEG, PNG or WebP photos" | The file isn't an image the app can read. Choose a photo. |
| "That photo is too large" | Over 10 MB. Most phone cameras are well under this. |
| "We couldn't analyse this photo right now. Please try again." | The AI service is unavailable or slow. Nothing was lost — try again. |
| "We can only read PDF diet plans" | The plan must be a PDF, not a Word document or a photo. |
| "We couldn't read this diet plan right now." | Either the service is down or the file can't be read. Try again, or try a different PDF. |
| "No active diet plan yet." | You haven't confirmed a plan. Upload one to get a checklist. |
| "Read from a scanned document – please check every rule carefully." | Not an error. Your PDF was an image, so the reading is less reliable. Check the rules. |
| Back at the login screen unexpectedly | Your session expired. Log in again; nothing is lost. |
