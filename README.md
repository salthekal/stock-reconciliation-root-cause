# Stock Reconciliation and Loss Root-Cause Analysis

Root-cause analysis of the **real stock adjustments** of a European B2B wholesaler. The question is the one every warehouse and 3PL team gets at month end: *why does the system not match the shelf, who owns each loss, and where should we count?*

**Data:** [UCI Online Retail II](https://archive.ics.uci.edu/dataset/502/online+retail+ii): 1,067,371 real invoice lines from a UK-based giftware wholesaler that sells to businesses across Europe, from 1 Dec 2009 to 9 Dec 2011. The Netherlands is its second-largest export market (23 Dutch customers). Next to sales and credit notes, the warehouse booked **6,055 stock adjustments** as zero-price lines with a free-text note, such as "damaged", "wet pallet", "missing", "wrong code", "found" or "sold on ebay". Values are in GBP at each SKU's median selling price.

## Key findings

| | |
|---|---:|
| Sales, 4,707 product SKUs | £20.1m |
| Stock written down (3,426 lines, 567,801 units) | **£1.07m** (5.3% of sales) |
| Stock added back (2,629 lines) | £0.47m |
| **Write-downs with no reason recorded** | **81% of lines, 55% of value** |
| Largest known cause: damage (307 lines) | £328k |
| SKUs written down and later found again | 115 SKUs: **45% of the units** reappeared, after a median **89 days** |
| Write-downs as % of sales: A / B / C items | 3.3% / 8.9% / **27.2%** |
| Credit notes as % of sales (all markets / Netherlands) | 3.6% / **0.7%** |
| SKUs with no sale in the last 6 months, still handled in the warehouse | **1,026** of 1,343 |
| Exact duplicate invoice lines to remove before any reconciliation | 34,335 |

![Write-downs by cause](outputs/charts/writedowns_by_cause.png)

**1. Most losses have no owner.** 2,783 of 3,426 write-down lines (£586k) carry no reason at all. Without a cause, a loss cannot be charged to a carrier, a supplier or the 3PL, and nobody can fix the process behind it. **Action:** make the reason code mandatory on every adjustment, using a short list (damage, lost, wrong code, found, other channel, sample) plus who found it, where and when.

**2. Damage is the biggest known cause, at £328k.** The notes point to handling and storage: "smashed", "crushed", "wet pallet", "water damaged", "mouldy", "rusty". Wet and rusty stock is a building and storage problem, not a picking one. **Action:** log damage the same day by location and SKU, and fix the zones that repeat. Damage done in the warehouse goes to the 3PL under the contract.

**3. "Lost" is often not lost.** On 115 SKUs, stock was written down and later booked back as found: 21,749 of 48,274 units, after a median of 89 days. That is a location or counting error, not a loss. **Action:** a blind recount and a search of nearby locations before any write-off above a set value, and a "found" adjustment that must reference the original write-down.

**4. Two process gaps show up in the notes themselves.**
- **Other sales channels not synced:** 60 write-downs (£23k) are for stock "sold on dotcom / ebay / amazon" that never reached the stock system. That is an interface problem.
- **Wrong code or mix-up:** 45 lines (£54k), and 10 more booked back, are wrong-code or mixed-up picks between look-alike items. **Action:** scan to confirm picks on look-alike SKUs.

**5. Count where the risk is, not only where the value is.** A items (top 80% of sales) lose 3.3% of their sales value, but C items lose **27.2%**. A plan that counts A items *and* any SKU with 3 or more past write-downs every month covers 55% of the write-down value with 1,125 SKUs. Quarterly counts on the rest cover the other 45%. SKUs with no history of losses drop to twice a year.

![ABC](outputs/charts/writedowns_by_abc.png)
![Count plan](outputs/charts/count_plan.png)

**6. Returns differ sharply by market.** Credit notes are 3.6% of sales overall: 3.7% in the UK, 5.6% in France, 13.1% in Spain, but only **0.7% for the 23 Dutch customers** (£550k of sales). Returns need their own inspection flow and SLA so they do not sit between the warehouse system and the ERP.

![Returns by market](outputs/charts/returns_by_market.png)

**7. Slow stock still takes space and effort.** 1,343 SKUs had no sale in the last 6 months of the data, and 1,026 of them were still being adjusted after their last sale, so they were still on the shelves. **Action:** a monthly ageing review with a decision (clear, return to the supplier, scrap) for every SKU without a sale for 180 days.

![Monthly](outputs/charts/monthly_trend.png)

## Method

1. **Clean:** split real products (5-digit codes) from postage, fees, manual and bank-charge codes, and split sales, credit notes and zero-price internal adjustments. Check duplicates and lines without a customer ID ([`data_quality.csv`](outputs/data_quality.csv)).
2. **Classify** every adjustment note into a root cause with keyword rules ([`analysis.py`](src/analysis.py)). Blank notes, "?" and product names typed into the note field count as "no reason recorded".
3. **Value** each line at the SKU's median selling price (cost prices are not in the data).
4. **Pair** write-downs with later "found" or count corrections on the same SKU.
5. **Profile** every SKU: ABC by sales value, XYZ by monthly demand variability, write-down rate, return rate and days since last sale ([`sku_profile.csv`](outputs/sku_profile.csv)). Build the risk-based count plan from that profile.

## AI check of the keyword rules

Keyword rules are fast and easy to audit, but they read words, not meaning. So I had an LLM (Claude) read all 541 distinct adjustment notes next to the rule's answer and flag where the rule was wrong or missed a reason. I checked each flag and accepted 53 corrections ([`ai_review.py`](src/ai_review.py), [`ai_note_review_changes.csv`](outputs/ai_note_review_changes.csv)).

- **The rules made real mistakes.** 27 lines were product names read as reasons: "watering can" and "hot water bottle" matched the damage word "water", and "gift tags" matched "gift".
- **The AI found a cause the rules did not have: invoice and credit mistakes** ("zebra invcing error", "incorrectly credited", "my error"). Worth about £41k at selling price, most of it previously filed under "wrong code".
- **It also found supplier quantity differences** ("carton qnty was 216 not 144") and reasons hidden in typos ("dagamed", "damges").
- **But the big gap stays.** Write-down value with no reason went only from 55.0% to 52.7%. Most notes are blank, "?" or a product name, and no model can read a reason that was never written. The fix is a process one: a required reason list on the adjustment screen.

## How I built this with AI

- **Finding the data.** I used Claude to search for a real dataset with stock adjustments and notes. It found the UCI Online Retail II data in an R package mirror that my environment could reach, and wrote `prepare.py` to load it.
- **Analysis code.** The AI drafted the cleaning, classification, pairing and SKU profile code. I checked the results against the raw lines, for example that every paired "found" line comes after its write-down and that the duplicate count matches the raw file.
- **Keyword rules, then an AI check.** I wrote the rules with the AI from the most common notes, then used the AI as a second reader of every note (above). The corrections are stored in the code, so the result can be rerun without an API key.
- **Charts and write-up.** The AI drafted the charts and this README; every number comes from the scripts.

## Limits

- Online Retail II is a UK gift wholesaler (2009 to 2011), not a 3PL warehouse. The methods carry over; the numbers do not.
- Values use the median selling price, because cost prices are not in the data, so they overstate the cost of a loss.
- "Lost then found" pairs a write-down with a later positive adjustment on the same SKU. It is a strong sign, not proof, that the same units came back.

## Files

`outputs/stock_adjustments.csv` (every adjustment with its cause), `adjustments_by_cause.csv`, `lost_then_found.csv`, `sku_profile.csv`, `abc_summary.csv`, `count_plan.csv`, `returns_by_market.csv`, `monthly_trend.csv`, `data_quality.csv`, `summary.csv`. The Power BI report layout is in [`powerbi/POWERBI_GUIDE.md`](powerbi/POWERBI_GUIDE.md).

## Run it

```bash
pip install -r requirements.txt
cd src
python prepare.py   # downloads the real dataset (R data package copy of UCI 502) into data/raw/
python analysis.py
python charts.py
python ai_review.py  # AI check of the keyword rules
```

Data source: Chen, D. (2012/2019). *Online Retail II*. UCI Machine Learning Repository, CC BY 4.0. https://doi.org/10.24432/C5CG6D
