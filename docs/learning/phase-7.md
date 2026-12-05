# Phase 7 Learning Guide: Referenced Education Modules

## What Was Built

- **Verified JSON Articles (`backend/app/content/*.json`):** Authored 7 original educational articles (`cycle-phases`, `menstrual-hygiene`, `period-pain`, `pcos-pcod`, `nutrition`, `exercise-and-yoga`, `reproductive-health`), each marked `review_status: "needs human review"`, with `seek_care_if` guidance and verified HTTPS references from NHS, WHO, MedlinePlus (NIH), and the U.S. Office on Women's Health.
- **Startup Validation & Public API (`education_service.py`, `routes/education.py`):** Validates every JSON file at app startup, serves `GET /api/v1/education` (with category filter and search) and `GET /api/v1/education/{slug}` (with safe slug validation and `404` for unknown slugs).
- **Frontend Library & Reader (`Learn.jsx`, `Article.jsx`):** Category chips, search bar, readable article layout, `"Seek medical care if"` alert card, references list, and educational disclaimer.

## Human Review Checklist (Claim & Link Pairs)

Please verify each claim against its linked source before changing `review_status` from `"needs human review"`:

- [ ] **Cycle Phases (`cycle-phases.json`):** Normal cycle 21–35 days; period 2–7 days (avg ~5, heaviest first 2 days) → [NHS Periods](https://www.nhs.uk/conditions/periods/) & [OWH Your menstrual cycle](https://womenshealth.gov/menstrual-cycle/your-menstrual-cycle)
- [ ] **Menstrual Hygiene (`menstrual-hygiene.json`):** Change tampons at least every 8 hours; menstrual cups up to 12 hours; TSS warning signs → [NHS Periods](https://www.nhs.uk/conditions/periods/) & [NHS Toxic shock syndrome](https://www.nhs.uk/conditions/toxic-shock-syndrome/)
- [ ] **Period Pain (`period-pain.json`):** Prostaglandins cause primary cramps; endometriosis/fibroids/adenomyosis in secondary dysmenorrhea; heat & light movement → [NHS Period pain](https://www.nhs.uk/symptoms/period-pain/) & [MedlinePlus Period Pain](https://medlineplus.gov/periodpain.html)
- [ ] **PCOS/PCOD (`pcos-pcod.json`):** Affects ~10%–13% of reproductive-age women; many undiagnosed; irregular periods, hyperandrogenism, metabolic risks → [WHO PCOS Fact Sheet](https://www.who.int/news-room/fact-sheets/detail/polycystic-ovary-syndrome) & [MedlinePlus Menstruation](https://medlineplus.gov/menstruation.html)
- [ ] **Nutrition (`nutrition.json`):** Balanced food groups; ~18 mg/day iron for ages 19–50; heavy bleeding can cause iron-deficiency anemia → [OWH Healthy eating](https://womenshealth.gov/healthy-eating/healthy-eating-and-women) & [OWH Iron-deficiency anemia](https://womenshealth.gov/a-z-topics/iron-deficiency-anemia)
- [ ] **Exercise & Yoga (`exercise-and-yoga.json`):** Regular physical activity supports heart/mood/chronic disease prevention; light movement/relaxation eases cramps → [OWH Getting active](https://womenshealth.gov/getting-active), [NHS Exercise](https://www.nhs.uk/live-well/exercise/), [MedlinePlus Period Pain](https://medlineplus.gov/periodpain.html)
- [ ] **Reproductive Health (`reproductive-health.json`):** WHO definition of sexual & reproductive health and bodily autonomy → [WHO SRH](https://www.who.int/teams/sexual-and-reproductive-health-and-research-(srh)) & [MedlinePlus Menstruation](https://medlineplus.gov/menstruation.html)

## 5 Viva Questions & Answers

1. **Why do we validate all education JSON files during `create_app()` at startup?**
   *Answer:* Validating at startup fails fast if a JSON file is malformed, missing references, or has an invalid slug, instead of crashing unexpectedly when a user opens `/learn`.

2. **How does `find_article_by_slug` prevent path traversal attacks?**
   *Answer:* It checks the slug against `^[a-z0-9-]+$` and looks it up in the pre-loaded in-memory list rather than joining user input into a filesystem path.

3. **Why are `/api/v1/education` and `/learn` public (no JWT required)?**
   *Answer:* Section 6 specifies that health education is publicly accessible so any visitor can read reliable menstrual health information before creating an account.

4. **Why does every article have `"review_status": "needs human review"`?**
   *Answer:* Health content generated or summarized by AI must be verified by a human against the cited primary sources before being marked reviewed.

5. **Why does each article include a `"Seek medical care if"` section?**
   *Answer:* As an educational-only platform, highlighting red-flag symptoms clearly helps users recognize when they should consult a healthcare professional.
