# Plan

- **Who uses it:** a CPG brand manager in the monthly promotion review. The engagement manager in the analytics
  pod brings the screen to the meeting.
- **The one question:** did this promotion make money?
- **Data model:** the sales team's tables (`sales_weekly`, `skus`) and finance's tables (`sku_costs`,
  `promotions`, `promo_skus`). `promo_truth` is the generator's answer key, used only to mark the SQL.
- **Calculation (SQL views):** baseline is the last 4 ordinary weeks. Net margin = margin on extra units, minus
  the discount, minus the fee, plus or minus the two weeks after. Red and green must survive a 5% baseline error.
- **No model.** A finance audience has to be able to check the sum by hand.
- **Prototype:** one table, one row per promotion, filters for month, retailer and brand, a switch between
  today's sales report and the scorecard, a switch for the two weeks after, and the SKUs behind a row.
- **Test scenarios, different from the main data (hand-made, run through the same SQL):**
  1. A deep discount that raises sales 60% and still loses money.
  2. A promotion that looks fine until the two quiet weeks after it are counted.
  3. Back-to-back promotions with no ordinary weeks to compare with: must say "Not scored".
- **Headline number:** share of promotions that lost money, and how many of those had raised sales.
- **Analyst hours saved:** not claimed. Nothing here measures it; the pilot would.
