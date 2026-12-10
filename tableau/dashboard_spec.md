# Tableau dashboard spec

`python helpers.py` writes both files. Synthetic data.

- **Data source:** `scorecard.csv` (one row per promotion) related to `sku_detail.csv` (one row per SKU) on `promo_id`.
- **Colour for `flag`:** Lost money `#b3261e`, Too close `#c98a00`, Made money `#1a6e34`.
- **Sheets:**
  - *Headline*: text. Calculated field `SUM(IF [flag]="Lost money" THEN 1 ELSE 0 END)` of `COUNT([promo_id])`.
  - *Scorecard*: text table. Rows: retailer, brand, mechanic, start week. Values: units, uplift, revenue,
    `[product_cost]+[fixed_fee]` as cost, net margin. Colour: flag. Sort: net margin, lowest first.
  - *SKUs*: text table from `sku_detail.csv`. Rows: SKU name. Values: base units, promo units, price, unit cost.
- **Layout (1200 × 800):** Headline on top, filters (month of start week, retailer, brand) in one row, Scorecard below,
  SKUs at the bottom.
- **Click steps:** connect both files, build the relationship, make the three sheets, add them to a dashboard, show the
  three filters and apply them to all sheets, then add a dashboard action: Filter, source Scorecard, target SKUs, on
  Select, clearing excludes all values.
- **Published link:** not published yet.
