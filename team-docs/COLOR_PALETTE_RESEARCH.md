# Color palette research — Dastarkhwan AI (restaurant agentic OS)

**Date:** 2026-12-13  
**Scope:** Customer ordering UI + staff/kitchen admin, Pakistani halal positioning, voice/chat agent.

## Why the current palette feels “off”

Current tokens (see `web/src/app/globals.css`) mix:

| Role | Approx. hex | Problem |
|------|-------------|---------|
| Primary brand | `#C2410C` (terracotta) | Used on **large** surfaces (hero CTAs, full “Order Now” card, nav pills, logo) — not reserved as a **10% accent** |
| Halal / live | `#0F5132` (forest green) | Second strong hue at similar visual weight to orange |
| Admin brand | `#B45309` (amber) | Third warm primary in the same product |
| Secondary CTA | `#1C1917` (ink) | Competes with orange as another “primary” button color |

This breaks the **60–30–10** hierarchy advocated for SaaS and ordering UIs: ~60% calm neutrals, ~30% structural surfaces, ~10% chromatic accent for CTAs and active states ([LetsGroto — 60-30-10 in UX](https://www.letsgroto.com/blog/60-30-10-rule), [ColorFYI — color proportion](https://colorfyi.com/blog/color-proportion-rule/)). Food apps can use warm hues, but research on adoption still ties appetite to colour while implying **intentional** use ([ACM — colour and food delivery app adoption](https://doi.org/10.1145/3162957.3163018)). Saudi FDA UI research stresses **minimal palettes that harmonize with branding**, not many saturated primaries ([PNU — food delivery UI study PDF](https://pnu.edu.sa/ar/Departments/ScientificSocieties/SaudiArtDesignJournal/Documents/2024/9.pdf)).

For **Pakistan / halal** positioning: green reads trust, halal, and locality, but flat “flag green” plus another saturated primary (orange) often feels generic or departmental ([OneSource — colour psychology for Pakistani brands](https://www.onesourcesoft.com/colour-psychology-pakistani-brands/)). Successful local grill rebrand used **olive + charcoal + cream** to avoid the red/yellow sea ([Digital Lineup — Spice & Grill](https://digitallineup.com/blog/restaurant-branding-in-pakistan/)). BBQ identity used **coal, smoke, cream, flame orange** with orange named for **heat**, not page background ([Silentt — Mehfil Barbecue](https://silenttdesign.com/work/mehfil-barbecue-brand-identity/)).

**Warm SaaS** pattern (relevant to “agentic OS”): cream/white carry the layout; **one** warm colour for primary actions; **teal** (or cool secondary) for links/data so the two never fight ([Inspireca — Warm SaaS](https://inspireca.design/design-skills/warm-saas)). **Runway** uses cream + espresso text + **single amber** only on CTAs ([Refero — Runway style](https://styles.refero.design/style/874aaea0-c718-454e-8a58-f3beed1284ec)).

---

## Recommended direction (best fit for Dastarkhwan)

### **Option A — “Dastarkhwan Heritage” (recommended)**

*Premium Pakistani table: charcoal grill, cream linen, herb green, one spice accent.*

| Token | Hex | Use (60–30–10) |
|-------|-----|----------------|
| `--canvas` | `#F8F2EB` | 60% — page background (cream) |
| `--surface` | `#FFFFFF` | Cards, inputs |
| `--surface-soft` | `#F0EBE3` | Secondary panels |
| `--border-warm` | `#E3DCD2` | Dividers |
| `--ink` | `#2F2B25` | Primary text (warm charcoal, not pure black) |
| `--ink-muted` | `#6B6560` | Body secondary |
| **`--brand-primary`** | `#8A6642` or `#9C6B4E` | **10%** — primary CTA, active nav, logo mark (muted **saffron/earth**, not bright orange) |
| **`--brand-primary-hover`** | `#735538` | Hover |
| **`--brand-soft`** | `#F3E8DC` | Selected nav, subtle highlights |
| **`--trust`** | `#2F4F3E` | Halal, LIVE badge, success labels only (bottle green, not neon) |
| **`--trust-soft`** | `#E8F0EB` | Halal chip background |
| Secondary actions | `#2F2B25` outline or `#F0EBE3` fill | “Talk to AI” — not a second filled primary |

**Do not:** fill entire feature cards with brand colour; use **white card + terracotta CTA inside** (food stays hero).

**Admin:** keep **cool slate** shell (`#F8FAFC` / `#0F172A` text) but set `--admin-brand` to **same** `#8A6642` (or charcoal `#2F2B25`) so staff UI feels one product, not a second amber app.

---

### **Option B — “Spice & Grill” (differentiation on the street)**

Directly aligned with proven Pakistan grill branding ([Spice & Grill](https://digitallineup.com/blog/restaurant-branding-in-pakistan/)):

| Role | Hex |
|------|-----|
| Olive (accent / sections) | `#8A996E` |
| Charcoal (text, dark CTA) | `#2F2B25` |
| Cream (background) | `#F8F2EB` |
| Flame (10% only) | `#D4642C` muted flame for “Order” buttons |

Green halal badge: olive itself can stand in for “fresh/halal” without a second green.

---

### **Option C — “Agentic clarity” (tech-forward OS)**

For emphasizing AI/kitchen ops over rustic food photography:

| Role | Hex |
|------|-----|
| Canvas | `#FAFAF9` (stone) |
| Ink | `#1C1917` |
| Primary CTA | `#C2410C` → **desaturate** to `#B3533A` (paprika) |
| Links / AI / data | `#0F766E` (teal) — chat highlights, links, charts ([Warm SaaS](https://inspireca.design/design-skills/warm-saas)) |
| Halal | `#166534` text on `#ECFDF5` — semantic only |

Orange appears **only** on one primary button per screen; teal owns conversational UI.

---

## Operational rules (any option)

1. **One filled primary colour** per view (order, chat, checkout).
2. **Green = semantics** (halal, live, success) — max ~5% of pixels, never a second hero card colour.
3. **Remove duplicate primaries:** align `terracotta`, `admin-brand`, and `warn-text` to one hue family.
4. **Large orange blocks → neutral cards** + photo + single CTA (appetite research + [Cheezy Crust case study — food as hero](https://ai-powered-product-designer.vercel.app/work/cheezy-crust)).
5. **Contrast:** primary CTA vs cream background ≥ 4.5:1 (WCAG AA); test `#8A6642` and `#B3533A` on `#F8F2EB`.

## Suggested next step in code

Remap `web/src/app/globals.css` `:root` to **Option A** (or B), then:

- Change home “Order Now” tile from solid orange to **white/soft surface** with olive or earth CTA.
- Unify `Badge` LIVE (green) vs nav active (brand-soft) — never orange pill + green dot + orange card in one viewport.
- Set `admin-brand` = customer `brand-primary`.

---

## Sources

- Satcharoen, K. (2017). *The influence of colour on intention to adopt food delivery service mobile app.* ICCIP. [DOI 10.1145/3162957.3163018](https://doi.org/10.1145/3162957.3163018)
- Saudi Art & Design Journal (2024). Food delivery app UI minimalism. [PDF](https://pnu.edu.sa/ar/Departments/ScientificSocieties/SaudiArtDesignJournal/Documents/2024/9.pdf)
- OneSourceSoft (2026). Colour psychology for Pakistani brands. [Article](https://www.onesourcesoft.com/colour-psychology-pakistani-brands/)
- Digital Lineup (2026). Restaurant branding Pakistan — Spice & Grill. [Article](https://digitallineup.com/blog/restaurant-branding-in-pakistan/)
- LetsGroto. 60–30–10 rule in UX. [Article](https://www.letsgroto.com/blog/60-30-10-rule)
- Inspireca. Warm SaaS (orange + teal split). [Article](https://inspireca.design/design-skills/warm-saas)
- Refero. Runway design system (single amber accent). [Style](https://styles.refero.design/style/874aaea0-c718-454e-8a58-f3beed1284ec)