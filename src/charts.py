import os
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mt

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "outputs")
CH = os.path.join(OUT, "charts")
os.makedirs(CH, exist_ok=True)
plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False})
BLUE, GREY, ORANGE, RED, GREEN = "#2B6CB0", "#A0AEC0", "#DD6B20", "#C53030", "#2F855A"
gbp = mt.FuncFormatter(lambda x, _: f"£{x/1000:,.0f}k")
SRC = "Data: UCI Online Retail II, 1,067,371 invoice lines, Dec 2009 - Dec 2011"

bc = pd.read_csv(f"{OUT}/adjustments_by_cause.csv")
abc = pd.read_csv(f"{OUT}/abc_summary.csv")
tr = pd.read_csv(f"{OUT}/monthly_trend.csv")
mk = pd.read_csv(f"{OUT}/returns_by_market.csv")
plan = pd.read_csv(f"{OUT}/count_plan.csv")

# 1. write-downs by cause
w = bc[bc.direction == "Stock written down"].copy()
w["value"] = -w.value_gbp
w = w.sort_values("value")
fig, ax = plt.subplots(figsize=(8.5, 4))
cols = [RED if c == "No reason recorded" else BLUE for c in w.cause]
ax.barh(w.cause, w.value, color=cols)
tot = w.value.sum()
for i, (v, n) in enumerate(zip(w.value, w.lines)):
    ax.text(v + tot * 0.005, i, f"£{v/1000:,.0f}k  ({n} lines)", va="center", fontsize=8.5)
ax.xaxis.set_major_formatter(gbp)
ax.set_xlim(0, w.value.max() * 1.35)
ax.set_title(f"Stock written down by root cause: £{tot/1e6:.2f}m at selling price\n"
             f"81% of lines (55% of value) had no reason recorded")
ax.set_xlabel(SRC, fontsize=8)
plt.tight_layout(); plt.savefig(f"{CH}/writedowns_by_cause.png", dpi=150); plt.close()

# 2. write-downs vs sales by ABC class
fig, ax = plt.subplots(figsize=(7, 3.6))
ax.bar(abc.abc, abc.writedown_pct_of_sales, color=[BLUE, ORANGE, RED])
for i, (v, s) in enumerate(zip(abc.writedown_pct_of_sales, abc.skus)):
    ax.text(i, v + 0.5, f"{v:.1f}%\n({s:,} SKUs)", ha="center", fontsize=9)
ax.yaxis.set_major_formatter(mt.PercentFormatter())
ax.set_ylim(0, abc.writedown_pct_of_sales.max() * 1.3)
ax.set_xlabel("ABC class by sales value (A = top 80% of sales)")
ax.set_title("Write-downs as % of sales: small items lose the most")
plt.tight_layout(); plt.savefig(f"{CH}/writedowns_by_abc.png", dpi=150); plt.close()

# 3. monthly trend
tr["m"] = pd.PeriodIndex(tr.m, freq="M").to_timestamp()
fig, ax1 = plt.subplots(figsize=(8.5, 3.6))
ax1.bar(tr.m, tr.written_down_gbp, width=20, color=GREY, label="Written down (left)")
ax1.yaxis.set_major_formatter(gbp)
ax2 = ax1.twinx()
ax2.plot(tr.m, tr.sales_gbp, color=BLUE, lw=2, label="Sales (right)")
ax2.yaxis.set_major_formatter(mt.FuncFormatter(lambda x, _: f"£{x/1e6:.1f}m"))
ax2.spines["top"].set_visible(False)
ax1.set_title("Monthly write-downs vs sales")
h1, l1 = ax1.get_legend_handles_labels(); h2, l2 = ax2.get_legend_handles_labels()
ax1.legend(h1 + h2, l1 + l2, frameon=False, loc="upper left", fontsize=8)
plt.tight_layout(); plt.savefig(f"{CH}/monthly_trend.png", dpi=150); plt.close()

# 4. credit rate by market (top 10 markets by sales)
t = mk.head(10).sort_values("credit_rate_pct")
fig, ax = plt.subplots(figsize=(7.5, 3.8))
ax.barh(t.Country, t.credit_rate_pct, color=[ORANGE if c == "Netherlands" else BLUE for c in t.Country])
for i, (v, s) in enumerate(zip(t.credit_rate_pct, t.sales_gbp)):
    ax.text(v + 0.2, i, f"{v:.1f}%  (sales £{s/1000:,.0f}k)", va="center", fontsize=8.5)
ax.xaxis.set_major_formatter(mt.PercentFormatter())
ax.set_xlim(0, t.credit_rate_pct.max() * 1.5)
ax.set_title("Credit notes (returns and cancellations) as % of sales, top 10 markets")
plt.tight_layout(); plt.savefig(f"{CH}/returns_by_market.png", dpi=150); plt.close()

# 5. count plan
fig, ax = plt.subplots(figsize=(7.5, 3.4))
ax.bar(plan.count_every, plan.share_of_writedowns, color=[BLUE, ORANGE, GREY])
for i, (v, s, c) in enumerate(zip(plan.share_of_writedowns, plan.skus, plan.counts_per_year)):
    ax.text(i, v + 1.5, f"{v:.0f}% of write-down value\n{s:,} SKUs, {c:,} counts/yr", ha="center", fontsize=8.5)
ax.set_ylim(0, 75)
ax.yaxis.set_major_formatter(mt.PercentFormatter())
ax.set_title("Risk-based cycle count plan: count where value and past losses are")
plt.tight_layout(); plt.savefig(f"{CH}/count_plan.png", dpi=150); plt.close()
print("charts saved")
