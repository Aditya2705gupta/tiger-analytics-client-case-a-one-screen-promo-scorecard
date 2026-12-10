-- Every query starts with "-- name: <query_name>". helpers.py runs them by name.
-- Postgres (Neon). The margin calculation itself is in views.sql.

-- name: scorecard
-- The screen: one row per promotion, newest first.
SELECT * FROM promo_scorecard ORDER BY start_week DESC, promo_id;

-- name: sku_detail
-- The drill-down: the SKUs behind each promotion.
SELECT m.*, s.sku_name
FROM promo_sku_margin m JOIN skus s USING (sku_id)
ORDER BY m.promo_id, m.sku_id;

-- name: headline
-- What share of promotions lost money, and how many of those had raised sales.
SELECT COUNT(*) AS promos,
       COUNT(*) FILTER (WHERE flag = 'Lost money') AS lost,
       COUNT(*) FILTER (WHERE flag = 'Too close')  AS too_close,
       COUNT(*) FILTER (WHERE flag = 'Made money') AS made,
       COUNT(*) FILTER (WHERE flag = 'Lost money' AND uplift > 0) AS lost_but_sales_rose,
       ROUND(100.0 * COUNT(*) FILTER (WHERE flag = 'Lost money') / COUNT(*)) AS lost_pct,
       ROUND(SUM(net_margin) FILTER (WHERE flag = 'Lost money')::numeric) AS lost_usd,
       ROUND(SUM(net_margin)::numeric) AS net_usd,
       ROUND(100 * MIN(uplift) FILTER (WHERE flag = 'Lost money')::numeric) AS lowest_uplift_of_lost
FROM promo_scorecard;

-- name: by_month
-- Each monthly review: promotions flagged, and the running loss across the year.
WITH monthly AS (
  SELECT DATE_TRUNC('month', start_week)::date AS month, COUNT(*) AS promos,
         COUNT(*) FILTER (WHERE flag = 'Lost money') AS lost,
         COALESCE(SUM(net_margin) FILTER (WHERE flag = 'Lost money'), 0) AS lost_usd
  FROM promo_scorecard GROUP BY 1
)
SELECT month, promos, lost, ROUND(lost_usd::numeric) AS lost_usd,
       ROUND(SUM(lost_usd) OVER (ORDER BY month)::numeric) AS running_lost_usd
FROM monthly ORDER BY month;

-- name: by_mechanic
-- Which kind of promotion loses, and the sales lift it gets.
SELECT mechanic, COUNT(*) AS promos, COUNT(*) FILTER (WHERE flag = 'Lost money') AS lost,
       COUNT(*) FILTER (WHERE flag = 'Made money') AS made,
       ROUND(100 * AVG(uplift)::numeric) AS avg_uplift_pct,
       ROUND(SUM(net_margin)::numeric) AS net_usd,
       ROUND((SUM(net_margin) / SUM(trade_spend))::numeric, 2) AS net_per_dollar_spent
FROM promo_scorecard GROUP BY mechanic ORDER BY net_usd;

-- name: where_money_goes
-- The pieces that add up to net margin, by flag and in total.
SELECT CASE WHEN GROUPING(flag) = 1 THEN 'All' ELSE flag END AS flag,
       ROUND(SUM(extra_margin)::numeric) AS extra_margin,
       ROUND(-SUM(discount_on_base)::numeric) AS discount_on_base,
       ROUND(-SUM(discount_on_extra)::numeric) AS discount_on_extra,
       ROUND(-SUM(fixed_fee)::numeric) AS fees,
       ROUND(SUM(after_margin)::numeric) AS weeks_after,
       ROUND(SUM(net_margin)::numeric) AS net_margin,
       ROUND(100 * (SUM(discount_on_base) / NULLIF(SUM(trade_spend), 0))::numeric) AS base_share_of_spend_pct
FROM promo_scorecard WHERE flag <> 'Not scored'
GROUP BY ROLLUP (flag) ORDER BY GROUPING(flag) DESC, flag;

-- name: by_retailer
-- Where promotions lose, ranked by net margin.
SELECT RANK() OVER (ORDER BY SUM(net_margin)) AS worst_rank, retailer, COUNT(*) AS promos,
       COUNT(*) FILTER (WHERE flag = 'Lost money') AS lost,
       ROUND(100 * AVG(uplift)::numeric) AS avg_uplift_pct,
       ROUND(SUM(trade_spend)::numeric) AS trade_spend,
       ROUND(SUM(net_margin)::numeric) AS net_usd
FROM promo_scorecard GROUP BY retailer ORDER BY worst_rank;

-- name: cost_rise_effect
-- Second-half promotions, scored with the right cost and again with January's cost, to see what a stale cost sheet hides.
WITH january AS (
  SELECT DISTINCT ON (sku_id) sku_id, unit_cost FROM sku_costs ORDER BY sku_id, valid_from::date
),
stale AS (
  SELECT m.promo_id,
         SUM((m.promo_units - m.base_units + m.after_units - m.after_base_units) * (m.net_price - j.unit_cost)
             - m.promo_units * m.net_price * m.discount_pct) AS net_before_fee,
         0.05 * SUM((m.base_units + m.after_base_units) * (m.net_price - j.unit_cost)) AS wobble
  FROM promo_sku_margin m JOIN january j USING (sku_id) GROUP BY m.promo_id
)
SELECT CASE WHEN s.start_week < DATE '2026-07-06' THEN 'Before the cost rise' ELSE 'After the cost rise' END AS period,
       COUNT(*) AS promos,
       COUNT(*) FILTER (WHERE s.flag = 'Lost money') AS lost,
       COUNT(*) FILTER (WHERE st.net_before_fee - s.fixed_fee + st.wobble < 0) AS lost_at_january_cost,
       ROUND(SUM(s.net_margin)::numeric) AS net_usd,
       ROUND(SUM(st.net_before_fee - s.fixed_fee)::numeric) AS net_usd_at_january_cost
FROM promo_scorecard s JOIN stale st USING (promo_id)
WHERE s.flag <> 'Not scored' GROUP BY 1 ORDER BY 1 DESC;

-- name: repeat_rule
-- "Should we repeat it?" If the same retailer's last promotion of this kind made or lost money, what did the next one do?
-- The earlier one must have ended at least two weeks before, so its result was known in time.
WITH history AS (
  SELECT p.promo_id, p.net_margin, p.flag, last.flag AS last_flag
  FROM promo_scorecard p CROSS JOIN LATERAL (
    SELECT flag FROM promo_scorecard q
    WHERE q.retailer = p.retailer AND q.mechanic = p.mechanic AND q.start_week + 7 * q.weeks::int + 14 <= p.start_week
    ORDER BY q.start_week DESC, q.promo_id DESC LIMIT 1) last
)
SELECT last_flag, COUNT(*) AS repeats, COUNT(*) FILTER (WHERE flag = 'Lost money') AS lost_again,
       ROUND(SUM(net_margin)::numeric) AS net_usd
FROM history GROUP BY last_flag ORDER BY net_usd;

-- name: best_promo
-- How much of the total depends on the single best promotion.
SELECT promo_id, mechanic, retailer, ROUND(net_margin::numeric) AS net_usd,
       ROUND((SUM(net_margin) OVER () - net_margin)::numeric) AS total_without_it
FROM promo_scorecard WHERE net_margin IS NOT NULL ORDER BY net_margin DESC LIMIT 1;

-- name: after_weeks_effect
-- What waiting two more weeks changes: net margin on promotion day one after it ends, against net margin with the two weeks counted.
SELECT COUNT(*) FILTER (WHERE net_margin - after_margin > 0 AND net_margin < 0) AS profit_turned_to_loss,
       COUNT(*) FILTER (WHERE after_margin < 0) AS promos_with_a_dip,
       ROUND(SUM(after_margin)::numeric) AS after_usd
FROM promo_scorecard WHERE flag <> 'Not scored';

-- name: check_against_truth
-- Only possible because the data is synthetic: does the flag agree with the true result the generator kept?
SELECT COUNT(*) AS promos,
       COUNT(*) FILTER (WHERE flag = 'Lost money' AND true_net_margin >= 0) AS wrong_red,
       COUNT(*) FILTER (WHERE flag = 'Made money' AND true_net_margin <= 0) AS wrong_green,
       COUNT(*) FILTER (WHERE SIGN(net_margin) = SIGN(true_net_margin)) AS same_sign,
       COUNT(*) FILTER (WHERE ABS(net_margin - true_net_margin) <= 0.05 * (base_margin + after_base_margin)) AS within_5pct
FROM promo_scorecard JOIN promo_truth USING (promo_id) WHERE flag <> 'Not scored';
