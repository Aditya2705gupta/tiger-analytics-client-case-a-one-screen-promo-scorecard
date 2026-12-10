-- The margin calculation, in one place. helpers.py creates these two views after loading the tables;
-- the queries in queries.sql read them. Inputs: sales_weekly (sales team); sku_costs, promotions, promo_skus (finance).

-- One row per promotion and SKU: what sold, what would have sold anyway, and the price and cost at that time.
CREATE VIEW promo_sku_margin AS
WITH promo AS (
  SELECT p.promo_id, p.retailer, ps.sku_id, p.weeks, p.discount_pct,
         p.start_week::date AS start_week,
         p.start_week::date + 7 * p.weeks::int AS end_week          -- first week after the promotion
  FROM promotions p JOIN promo_skus ps USING (promo_id)
),
sales AS (
  SELECT s.week_start::date AS week, s.retailer, s.sku_id, s.units,
         EXISTS (SELECT 1 FROM promo x WHERE x.retailer = s.retailer AND x.sku_id = s.sku_id
                 AND s.week_start::date >= x.start_week AND s.week_start::date < x.end_week) AS on_promo,
         EXISTS (SELECT 1 FROM promo x WHERE x.retailer = s.retailer AND x.sku_id = s.sku_id
                 AND s.week_start::date >= x.end_week AND s.week_start::date < x.end_week + 14) AS after_promo
  FROM sales_weekly s
),
price AS (
  SELECT sku_id, net_price, unit_cost, valid_from::date AS valid_from,
         LEAD(valid_from::date, 1, DATE '9999-12-31') OVER (PARTITION BY sku_id ORDER BY valid_from::date) AS valid_to
  FROM sku_costs
)
SELECT p.promo_id, p.sku_id, p.discount_pct, c.net_price, c.unit_cost,
       CASE WHEN b.clean_weeks = 4 THEN b.weekly END           AS baseline_weekly,
       CASE WHEN b.clean_weeks = 4 THEN b.weekly END * p.weeks AS base_units,
       d.units AS promo_units,
       CASE WHEN b.clean_weeks = 4 THEN b.weekly END * a.weeks AS after_base_units,
       a.units AS after_units,
       d.weeks_found = p.weeks AND b.clean_weeks = 4 AND c.unit_cost IS NOT NULL AS can_score
FROM promo p
LEFT JOIN price c ON c.sku_id = p.sku_id AND p.start_week >= c.valid_from AND p.start_week < c.valid_to
-- baseline: the last 4 ordinary weeks in the 12 before the promotion (not on promotion, not just after one)
CROSS JOIN LATERAL (
  SELECT AVG(units) AS weekly, COUNT(*) AS clean_weeks FROM (
    SELECT units FROM sales s
    WHERE s.retailer = p.retailer AND s.sku_id = p.sku_id AND NOT s.on_promo AND NOT s.after_promo
      AND s.week < p.start_week AND s.week >= p.start_week - 84
    ORDER BY s.week DESC LIMIT 4) last4
) b
CROSS JOIN LATERAL (
  SELECT COALESCE(SUM(units), 0) AS units, COUNT(*) AS weeks_found FROM sales s
  WHERE s.retailer = p.retailer AND s.sku_id = p.sku_id AND s.week >= p.start_week AND s.week < p.end_week
) d
-- the two weeks after, when shoppers use up what they stocked
CROSS JOIN LATERAL (
  SELECT COALESCE(SUM(units), 0) AS units, COUNT(*) AS weeks FROM sales s
  WHERE s.retailer = p.retailer AND s.sku_id = p.sku_id AND NOT s.on_promo
    AND s.week >= p.end_week AND s.week < p.end_week + 14
) a;

-- One row per promotion: net margin and the flag.
CREATE VIEW promo_scorecard AS
WITH sums AS (
  SELECT promo_id, BOOL_AND(can_score) AS can_score,
         SUM(base_units) AS base_units, SUM(promo_units) AS units,
         SUM(promo_units * net_price * (1 - discount_pct)) AS revenue,
         SUM(promo_units * unit_cost) AS product_cost,
         SUM((promo_units - base_units) * (net_price - unit_cost)) AS extra_margin,
         SUM(LEAST(promo_units, base_units) * net_price * discount_pct) AS discount_on_base,
         SUM(GREATEST(promo_units - base_units, 0) * net_price * discount_pct) AS discount_on_extra,
         SUM((after_units - after_base_units) * (net_price - unit_cost)) AS after_margin,
         SUM(base_units * (net_price - unit_cost)) AS base_margin,
         SUM(after_base_units * (net_price - unit_cost)) AS after_base_margin
  FROM promo_sku_margin GROUP BY promo_id
),
net AS (
  SELECT s.*, p.retailer, p.brand, p.mechanic, p.start_week::date AS start_week, p.weeks, p.fixed_fee,
         extra_margin + after_margin - discount_on_base - discount_on_extra - fixed_fee AS raw_net,
         0.05 * (base_margin + after_base_margin) AS wobble  -- what a 5% baseline error is worth
  FROM sums s JOIN promotions p USING (promo_id)
)
SELECT promo_id, retailer, brand, mechanic, start_week, weeks, units, base_units, revenue, product_cost, fixed_fee,
       extra_margin, discount_on_base, discount_on_extra, after_margin, base_margin, after_base_margin,
       discount_on_base + discount_on_extra + fixed_fee AS trade_spend,
       CASE WHEN can_score THEN units / NULLIF(base_units, 0) - 1 END AS uplift,
       CASE WHEN can_score THEN raw_net END AS net_margin,
       -- red and green must survive a baseline that is 5% too high or too low; the rest is too close to call
       CASE WHEN NOT can_score THEN 'Not scored'
            WHEN raw_net + wobble < 0 THEN 'Lost money'
            WHEN raw_net - wobble > 0 THEN 'Made money'
            ELSE 'Too close' END AS flag
FROM net;
