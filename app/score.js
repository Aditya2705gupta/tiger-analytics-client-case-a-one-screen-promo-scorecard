// Same rule as promo_scorecard in sql/views.sql; tests/test_project.py checks that the two agree on every row.
function score(p, countAfter) {
  if (p.flag === "Not scored") return { net: null, needed: null, flag: "Not scored" };
  const after = countAfter ? p.after_margin : 0;
  const net = p.extra_margin + after - p.discount_on_base - p.discount_on_extra - p.fixed_fee;
  const wobble = 0.05 * (p.base_margin + (countAfter ? p.after_base_margin : 0)); // a 5% baseline error
  const perLift = (p.extra_margin - p.discount_on_extra) / p.uplift; // margin earned per 100% of sales lift
  const needed = perLift > 0 ? (p.discount_on_base + p.fixed_fee - after) / perLift : null;
  const flag = net + wobble < 0 ? "Lost money" : net - wobble > 0 ? "Made money" : "Too close";
  return { net, needed, flag };
}
if (typeof module !== "undefined") module.exports = score;
