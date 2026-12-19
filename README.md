# 23 of 48 promotions lost money, and every one of them had raised sales

A one-screen promotion scorecard for a consumer goods brand. An independent project on **Tiger Analytics**, built
with public information by Aditya Gupta, B.Tech, NSUT. It is not affiliated with or endorsed by Tiger Analytics.

**Live prototype:** https://tiger-analytics-client-case-a-one-s.vercel.app | **Deck:** [report/report.pdf](report/report.pdf)

> **All promotion data is synthetic.** The findings show what the tool can find. They are not any company's real numbers.

## Problem

A sales report says a promotion sold more. It doesn't say whether the extra sales paid for the discount and the fee,
because those costs sit with finance. So a promotion that lost money looks like a win and gets repeated.

What is public, and what is my assumption:

- Consumer goods and retail are among the four industries that make up about 90% of Tiger Analytics' business
  ([The Invincible India](https://theinvincibleindia.in/tiger-analytics-deep-dive/)).
- Its published results are stated in margin: a data platform is credited with $17M of incremental margin for a
  large US grocery retailer ([YuSMP comparison](http://yusmpgroup.com/comparisons/best-ai-consulting-firms)).
- **Assumption:** that sales and cost are reviewed separately. I found no public source for it, so it is the first
  thing to ask a client.

## The customer

A brand manager who runs promotions with several retailers and sits in a monthly review.

1. They agree a discount and a fee with a retailer.
2. The promotion runs for two or three weeks.
3. The sales report shows units up.
4. They book it again. **This is where it hurts.**
5. Finance closes the books weeks later and the loss appears.

The second person is the analytics firm's engagement manager, who is asked which promotions to repeat. Tiger's CEO
describes the pressure on that team: "Earlier you needed 20 people. Now we are able to do the same level of work with
10 people" ([Hindu BusinessLine](https://www.thehindubusinessline.com/info-tech/tiger-analytics-eyes-an-ipo-as-company-inches-closer-to-1-billion-revenue/article70587969.ece/amp/)).
I found no public quote from a brand manager.

## Findings

1. **23 of 48 promotions (48%) lost money, $211k in all.** All 23 had raised sales, by at least 25%. In the first
   monthly cycle (March) it was 2 of 9.
2. **Repeating a loser loses again.** When the same retailer's last promotion of that type had lost, the next one
   lost 11 times out of 12, costing $104k.
3. **More than a third of the cost is a discount on sales the brand already had.** In the 23 losers, $298k of $813k spent went
   to units that would have sold anyway.
4. **An old cost sheet hides losses.** After a 6% cost rise in July, 16 of 24 promotions lost money. January's costs
   would show 10.
5. **Drugstores are the worst place to promote.** 10 of 12 lost there.
6. **One promotion carries the year.** Together the 48 made $66k. Without the best one they lost $26k.

## Recommendations

| Change | Owner | Expected effect (synthetic data) | How to test it |
|---|---|---|---|
| Don't repeat a promotion that just lost | Brand manager | Avoids up to $104k of losses | Half the brand and retailer pairs use the scorecard for three months |
| Ask drugstores for a lower fee or run a smaller discount | Pricing lead | 12 promotions there lost $89k net | Renegotiate two, and compare with the rest |
| Send the cost table before each review | Finance | Finds 6 more losses out of 24 | Score one month both ways |

## Product thinking

- **Why this first:** the brand manager can act on "did it make money?" today. Optimising comes after they trust the number.
- **Success metric:** share of losing promotions booked again. **Guardrail:** the brand's total sales don't fall more than 2%.
- **Smallest version:** one table, three filters, a red, amber or green result, and the sum behind each row.
- **Trade-off:** no forecast and no price model. Finance can check this sum by hand.
- **Analyst hours saved:** not claimed. Nothing here measures it; the pilot should.

## SQL queries

The margin calculation is in [sql/views.sql](sql/views.sql). Expected sales are the average of the last four ordinary
weeks. Net margin = margin on extra units − discount − fee ± the two weeks after. Red and green must survive a 5%
error in expected sales.

| Query | Purpose | Rows |
|---|---|---|
| `scorecard` | The screen, one row per promotion | 48 |
| `sku_detail` | The SKUs behind each promotion | 118 |
| `headline` | Share that lost money, and how many had raised sales | 1 |
| `by_month` | Each monthly review, with a running total | 8 |
| `by_mechanic` | Which type of promotion loses | 4 |
| `by_retailer` | Where promotions lose, ranked | 4 |
| `where_money_goes` | The pieces of net margin, with a rollup | 4 |
| `cost_rise_effect` | What an old cost sheet hides | 2 |
| `repeat_rule` | What happened when a promotion was repeated | 3 |
| `best_promo` | How much depends on the best promotion | 1 |
| `after_weeks_effect` | What the two weeks after change | 1 |
| `check_against_truth` | The flags against the true result | 1 |

## Walkthrough

The page opens on a Today and Fix flowchart, then the **Customer view**: the brand manager's October review in a
plain tool with Tiger Analytics' name in the bar. **Guide me** walks through every step below.

1. With the scorecard, 4 of 5 October promotions lost money, −$24,772. Tap **Open the biggest loss**: the drugstore
   snacks promotion lost −$11,286. Each bar is one piece of the sum, with its source table.
2. Tap **Don't book it again**. The loss is caught before the repeat.
3. Choose **Today's report** to compare: all five raised sales. Tap **Book the top seller again** (club store cereal,
   +166%), then **Finance closes the books**: it lost −$6,158, and the repeat is already booked.
4. Flip the switch to the **Tiger Analytics team view**: 23 of 48 promotions lost money, −$211k, all 23 with higher
   sales, and drugstores lost 10 of 12. Untick **Count the two weeks after** or pick a retailer and every number
   recomputes. **Check the numbers** links each figure to its SQL lines and CSV files.

## Tested with

Three hand-made cases, different from the main data, run through the same SQL:

| Case | Expected | Result |
|---|---|---|
| Deep discount, sales up 60% | Lost money, −$1,300 | Passed |
| Good promotion, then two quiet weeks | +$1,400 becomes −$600 | Passed |
| Back-to-back promotions, no ordinary weeks before | Not scored | Passed |

Also: the 40 red and green flags all agree with the true result, and the prototype's JavaScript agrees with the SQL
on all 48 rows.

## How I used AI and how I checked it

Claude wrote the data generator, SQL, prototype, tests and first drafts. The checks: hand-worked sums for the three
cases above, an answer key the SQL never sees, and a browser check of the opening screen on desktop and phone.

One correction: with the first set of made-up rates, 35 of 48 promotions lost, and three of the four types almost
always did. Nobody needs a scorecard for that, so the rates were softened. The 48% therefore depends on those choices.

## Decisions

- **Synthetic data.** The idea allowed a public extract, but the build has no web access, and public sales data has no costs.
- **An HTML screen, plus a Tableau spec.** The live link works without a Tableau account. [tableau/dashboard_spec.md](tableau/dashboard_spec.md) rebuilds it there.
- **Two claims left out** because the research doesn't support them: that Tiger staffs dedicated pricing roles, and that clients use separate spreadsheets.
- **The intro dialog and guide skip automated browsers**, so they don't cover the test screenshots.
- **No consumer app, so the "customer" is the client's brand manager** in a plain, neutral tool with the firm's name
  in the bar (no logo file). The team view is the analytics team's year-wide numbers.

## Limitations

- **The 48% comes from my assumptions** about discounts, sales lift and fees. Real numbers will differ. One promotion's 531% lift is unrealistically high.
- The answer key tests the expected-sales estimate. It uses the same margin formula, so it can't catch a wrong formula; the hand-worked cases do that.
- Shoppers switching from the brand's other products is not counted.
- The two weeks after are the only delayed effect counted, and all four ordinary weeks count equally.
- There is no consumer app to walk through, so the customer journey is assumed and drawn as a diagram.

## Reproduce

Needs a Postgres connection string in `.env` as `DATABASE_URL` (a free Neon database works) and Node for one test.

```bash
pip install -r requirements.txt
python generate_dataset.py      # writes data/*.csv (fixed seed)
python helpers.py               # loads Postgres, runs every query, writes app/data.json and the Tableau files
python -m pytest -q
```
