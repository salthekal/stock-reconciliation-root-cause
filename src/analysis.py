"""Stock adjustment root causes, returns, count strategy and slow stock on real wholesaler data.

Data: UCI Online Retail II, a UK-based B2B giftware wholesaler, 1,067,371 invoice lines
(1 Dec 2009 - 9 Dec 2011). Besides sales and credit notes, the warehouse booked stock
adjustments as zero-price lines with a free-text note ("damaged", "wet pallet", "missing",
"wrong code", "found", "sold on ebay" ...). Values are in GBP at the SKU's median selling price.
"""
import os
import re
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "..", "data")
OUT = os.path.join(HERE, "..", "outputs")
os.makedirs(OUT, exist_ok=True)

df = pd.read_pickle(os.path.join(DATA, "raw", "online_retail_ii.pkl"))
df["StockCode"] = df.StockCode.astype(str).str.upper()
df["is_credit"] = df.Invoice.astype(str).str.startswith("C")
product = df.StockCode.str.match(r"^\d{5}")            # real products; POST, DOT, M, BANK CHARGES etc. are not stock
END = df.InvoiceDate.max()

sales = df[product & ~df.is_credit & (df.Quantity > 0) & (df.Price > 0)].copy()
sales["value"] = sales.Quantity * sales.Price
price = sales.groupby("StockCode").Price.median()

credits = df[product & df.is_credit].copy()
credits["value"] = -credits.Quantity * credits.Price

adj = df[product & ~df.is_credit & (df.Price == 0) & df.CustomerID.isna()].copy()
adj["note"] = adj.Description.fillna("").str.strip().str.lower()
adj["value"] = adj.Quantity * adj.StockCode.map(price)

# ------------------------------------------------------------ 1. root-cause classification
RULES = [
    ("Damage", r"damag|smash|crush|broken|wet|mould|rust|faulty|discolou|water|crack|torn|unsaleable|destroy|thrown|throw away|smudge|zips|leak|dirty|scratch"),
    ("Sold on another channel, not booked", r"dotcom|ebay|amazon|website|online|sold as set"),
    ("Wrong code or mix-up", r"wrong|mix|sold as|invcd|incorrect|label|barcode|code"),
    ("Lost or missing", r"missing|lost|\bmia\b|gone|short|no stock|can'?t find|not found"),
    ("Found in stock", r"found|had been put aside|returned"),
    ("Count or check correction", r"check|count|adjust|reverse|stock"),
    ("Samples, display, given away", r"given|display|sample|donat|charity|gift|free"),
]


def classify(note, qty):
    if note in ("", "?", "??", "???"):
        return "No reason recorded"
    for name, pat in RULES:
        if re.search(pat, note):
            return name
    # product names typed into the note field (no reason given)
    return "No reason recorded" if qty < 0 else "Product name only (no reason)"


adj["cause"] = [classify(n, q) for n, q in zip(adj.note, adj.Quantity)]
adj["direction"] = np.where(adj.Quantity < 0, "Stock written down", "Stock added back")
adj[["Invoice", "StockCode", "Description", "Quantity", "InvoiceDate", "value", "cause", "direction"]].to_csv(
    f"{OUT}/stock_adjustments.csv", index=False)

by_cause = adj.groupby(["direction", "cause"]).agg(lines=("StockCode", "count"), units=("Quantity", "sum"),
                                                   value_gbp=("value", "sum")).round(0).reset_index()
by_cause.to_csv(f"{OUT}/adjustments_by_cause.csv", index=False)

neg = adj[adj.Quantity < 0]
pos = adj[adj.Quantity > 0]

# ------------------------------------------------------------ 2. written down, then found again?
lost_like = neg[neg.cause.isin(["Lost or missing", "No reason recorded", "Count or check correction"])]
found_like = pos[pos.cause.isin(["Found in stock", "Count or check correction", "Product name only (no reason)"])]
pairs = []
for sku, g in lost_like.groupby("StockCode"):
    f = found_like[found_like.StockCode == sku]
    if len(f):
        first_loss = g.InvoiceDate.min()
        later = f[f.InvoiceDate > first_loss]
        if len(later):
            pairs.append(dict(StockCode=sku, units_written_down=-g.Quantity.sum(), units_found_later=later.Quantity.sum(),
                              days_to_first_find=(later.InvoiceDate.min() - first_loss).days))
P = pd.DataFrame(pairs)
P.to_csv(f"{OUT}/lost_then_found.csv", index=False)

# ------------------------------------------------------------ 3. ABC on sales value and where adjustments hit
sku = sales.groupby("StockCode").agg(sales_value=("value", "sum"), units_sold=("Quantity", "sum"),
                                     orders=("Invoice", "nunique"), last_sale=("InvoiceDate", "max"),
                                     first_sale=("InvoiceDate", "min"))
sku = sku.sort_values("sales_value", ascending=False)
cum = sku.sales_value.cumsum() / sku.sales_value.sum()
sku["abc"] = np.where(cum <= 0.8, "A", np.where(cum <= 0.95, "B", "C"))
w = neg.groupby("StockCode").agg(units_written_down=("Quantity", lambda x: -x.sum()), value_written_down=("value", lambda x: -x.sum()),
                                 adjustment_lines=("Quantity", "count"))
sku = sku.join(w).fillna({"units_written_down": 0, "value_written_down": 0, "adjustment_lines": 0})
r = credits.groupby("StockCode").agg(units_returned=("Quantity", lambda x: -x.sum()), value_returned=("value", "sum"))
sku = sku.join(r).fillna({"units_returned": 0, "value_returned": 0})
sku["writedown_rate"] = (sku.units_written_down / sku.units_sold).round(4)
sku["return_rate_value"] = (sku.value_returned / sku.sales_value).round(4)
# monthly demand variability (XYZ)
mon = sales.assign(m=sales.InvoiceDate.dt.to_period("M")).groupby(["StockCode", "m"]).Quantity.sum().unstack(fill_value=0)
cv = (mon.std(axis=1) / mon.mean(axis=1)).reindex(sku.index)
sku["xyz"] = np.where(cv <= 0.5, "X", np.where(cv <= 1.0, "Y", "Z"))
# slow / dead: no sale in the last 180 days of the data, but sold before
sku["days_since_last_sale"] = (END - sku.last_sale).dt.days
sku["status"] = np.where(sku.days_since_last_sale > 365, "No sale > 12 months",
                 np.where(sku.days_since_last_sale > 180, "No sale 6-12 months",
                 np.where(sku.days_since_last_sale > 90, "No sale 3-6 months", "Active (sold in last 90 days)")))
adj_after = adj.groupby("StockCode").InvoiceDate.max()
sku["last_adjustment"] = adj_after.reindex(sku.index)
sku["handled_after_last_sale"] = sku.last_adjustment > sku.last_sale
sku.to_csv(f"{OUT}/sku_profile.csv")

abc_tab = sku.groupby("abc").agg(skus=("sales_value", "size"), sales_gbp=("sales_value", "sum"),
                                 written_down_gbp=("value_written_down", "sum"), skus_with_writedowns=("adjustment_lines", lambda x: (x > 0).sum()))
abc_tab["writedown_pct_of_sales"] = (abc_tab.written_down_gbp / abc_tab.sales_gbp * 100).round(2)
abc_tab.to_csv(f"{OUT}/abc_summary.csv")

# risk-based count plan: count often where value is high OR adjustments are frequent
sku["count_every"] = np.select(
    [(sku.abc == "A") | (sku.adjustment_lines >= 3), (sku.abc == "B") | (sku.adjustment_lines >= 1)],
    ["Monthly", "Quarterly"], "Twice a year")
plan = sku.groupby("count_every").agg(skus=("sales_value", "size"), sales_gbp=("sales_value", "sum"),
                                      written_down_gbp=("value_written_down", "sum"))
plan["share_of_writedowns"] = (plan.written_down_gbp / plan.written_down_gbp.sum() * 100).round(1)
plan["counts_per_year"] = plan.skus * plan.index.map({"Monthly": 12, "Quarterly": 4, "Twice a year": 2})
plan.to_csv(f"{OUT}/count_plan.csv")

# ------------------------------------------------------------ 4. returns by market
s_c = sales.groupby("Country").value.sum()
r_c = credits.groupby("Country").value.sum()
mk = pd.DataFrame({"sales_gbp": s_c, "credited_gbp": r_c}).fillna(0)
mk["credit_rate_pct"] = (mk.credited_gbp / mk.sales_gbp * 100).round(2)
mk = mk.sort_values("sales_gbp", ascending=False)
mk.to_csv(f"{OUT}/returns_by_market.csv")
nl = df[df.Country == "Netherlands"]

# ------------------------------------------------------------ 5. monthly trend
sales["m"] = sales.InvoiceDate.dt.to_period("M").astype(str)
neg = neg.assign(m=neg.InvoiceDate.dt.to_period("M").astype(str))
trend = pd.DataFrame({"sales_gbp": sales.groupby("m").value.sum(), "written_down_gbp": -neg.groupby("m").value.sum()}).fillna(0)
trend["writedown_per_1000_sales"] = (trend.written_down_gbp / trend.sales_gbp * 1000).round(2)
trend.to_csv(f"{OUT}/monthly_trend.csv")

# ------------------------------------------------------------ 6. data quality checks (what a reconciliation must clean first)
dq = {
    "Lines": len(df),
    "Lines without customer ID": int(df.CustomerID.isna().sum()),
    "Non-stock codes (postage, fees, manual, bank charges)": int((~product).sum()),
    "Credit note lines": int(df.is_credit.sum()),
    "Zero-price stock adjustment lines": len(adj),
    "Exact duplicate lines": int(df.duplicated().sum()),
    "Negative quantity on a normal invoice with a price": int(((~df.is_credit) & (df.Quantity < 0) & (df.Price > 0)).sum()),
}
pd.Series(dq).to_csv(f"{OUT}/data_quality.csv", header=["count"])

# ------------------------------------------------------------ summary
negv = -neg.value.sum()
nr = neg[neg.cause == "No reason recorded"]
S = {
    "Period": f"{df.InvoiceDate.min():%d %b %Y} - {END:%d %b %Y}",
    "Invoice lines": len(df),
    "Product SKUs sold": int(len(sku)),
    "Sales (GBP)": round(sales.value.sum()),
    "Stock adjustment lines": len(adj),
    "Write-down lines / units / value (GBP)": f"{len(neg)} / {int(-neg.Quantity.sum())} / {negv:,.0f}",
    "Added-back lines / units / value (GBP)": f"{len(pos)} / {int(pos.Quantity.sum())} / {pos.value.sum():,.0f}",
    "Write-downs with no reason recorded: lines (%)": round(len(nr) / len(neg) * 100, 1),
    "Write-downs with no reason recorded: value (%)": round(-nr.value.sum() / negv * 100, 1),
    "Write-downs with a known cause: value (GBP)": round(negv + nr.value.sum()),
    "SKUs written down and later found again": len(P),
    "Units found again vs written down on those SKUs": f"{int(P.units_found_later.sum()) if len(P) else 0} vs {int(P.units_written_down.sum()) if len(P) else 0}",
    "Median days from write-down to find": int(P.days_to_first_find.median()) if len(P) else None,
    "A items (SKUs) / share of sales": f"{int((sku.abc=='A').sum())} / 80%",
    "Write-down value on A items (%)": round(sku[sku.abc == 'A'].value_written_down.sum() / sku.value_written_down.sum() * 100, 1),
    "Credit notes as % of sales": round(credits.value.sum() / sales.value.sum() * 100, 2),
    "Netherlands: customers / sales (GBP) / credit rate (%)": f"{nl.CustomerID.nunique()} / {mk.loc['Netherlands','sales_gbp']:,.0f} / {mk.loc['Netherlands','credit_rate_pct']}",
    "SKUs with no sale in the last 6 months": int((sku.days_since_last_sale > 180).sum()),
    "  of which still adjusted after their last sale (still on the shelf)": int(((sku.days_since_last_sale > 180) & sku.handled_after_last_sale).sum()),
}
pd.Series(S).to_csv(f"{OUT}/summary.csv", header=["value"])
pd.set_option("display.width", 220)
for k, v in S.items():
    print(f"{k}: {v}")
print(by_cause.to_string())
print(abc_tab.to_string())
print(plan.to_string())
print(mk.head(8).to_string())
print(pd.Series(dq).to_string())
