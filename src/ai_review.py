"""AI second reading of the stock adjustment notes.

The keyword rules in analysis.py are fast and easy to audit, but they read words, not meaning.
I had an LLM (Claude) read every distinct note (540) next to the rule's answer and flag the ones
where the rule was wrong or missed a reason. I checked every flag by hand. The accepted
corrections are listed below, so the result is fixed and anyone can rerun it without an API key.
"""
import os
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "outputs")

PRODUCT = "Product name only (no reason)"
CORRECTIONS = {
    # 1. rules read a product name as a reason ("water" in "watering can", "gift" in "gift tags")
    **{n: PRODUCT for n in ["enamel watering can cream", "watering can blue elephant", "watering can pink bunny",
                            "chick grey hot water bottle", "chocolate hot water bottle", "fawn blue hot water bottle",
                            "hot water bottle tea and sympathy", "white skull hot water bottle",
                            "pack of 6 birdy gift tags", "travel card wallet dotcomgiftshop"]},
    # 2. reasons the rules missed (typos and other words)
    "breakages": "Damage", "dagamed": "Damage", "damges": "Damage",
    "poor quality": "Quality problem", "bad quality": "Quality problem", "non colour fast": "Quality problem",
    "fba": "Sold on another channel, not booked", "john lewis": "Sold on another channel, not booked",
    "debenhams": "Sold on another channel, not booked", "sold in set?": "Sold on another channel, not booked",
    "?sold individually?": "Sold on another channel, not booked",
    "show": "Samples, display, given away", "showroom": "Samples, display, given away",
    "for show": "Samples, display, given away", "mailout": "Samples, display, given away",
    "mailout addition": "Samples, display, given away", "rex use": "Samples, display, given away",
    "marked as 23343": "Wrong code or mix-up", "came as green?": "Wrong code or mix-up",
    "historic computer difference?....se": "Count or check correction", "amendment": "Count or check correction",
    "wedding co returns?": "Found in stock",
    # 3. a cause the rules did not have: invoice and credit mistakes
    **{n: "Invoice or credit error" for n in ["zebra invcing error", "entry error", "sale error", "invoice 506647",
                                              "eurobargain invc/credit", "lighthouse trading zero invc incorr",
                                              "merchant chandler credit error, sto", "did  a credit  and did not tick ret",
                                              "my error - connor", "michel oops", "incorrectly credited c550456 see 47",
                                              "incorrect credit", "stock creditted wrongly", "stock credited from royal yacht inc",
                                              "incorrect stock entry.", "wrong invc", "invcd as 84879?"]},
    # 4. another new cause: the supplier delivered a different quantity
    **{n: "Supplier delivery difference" for n in ["carton qnty was 216 not 144 as stat", "not rcvd in 10/11/2010 delivery",
                                                   "on cargo order", "wrong ctn size"]},
}

a = pd.read_csv(os.path.join(OUT, "stock_adjustments.csv"))
a["note"] = a.Description.fillna("").str.strip().str.lower()
a["ai_cause"] = [CORRECTIONS.get(n, c) for n, c in zip(a.note, a.cause)]
a["changed"] = a.cause != a.ai_cause
a["abs_value"] = a.value.abs()
a.to_csv(os.path.join(OUT, "ai_note_review.csv"), index=False)

ch = a[a.changed]
moves = ch.groupby(["cause", "ai_cause"]).agg(lines=("note", "size"), value_gbp=("abs_value", "sum")).round(0)
moves.sort_values("value_gbp", ascending=False).to_csv(os.path.join(OUT, "ai_note_review_changes.csv"))

neg = a[a.Quantity < 0]
noreason = ["No reason recorded", PRODUCT]
S = {
    "Distinct notes read": a.note.nunique(),
    "Corrections accepted": len(CORRECTIONS),
    "Adjustment lines changed": int(a.changed.sum()),
    "Value of changed lines (GBP, absolute)": round(ch.abs_value.sum()),
    "Rules: lines where a product name was read as a reason": int((ch.ai_cause == PRODUCT).sum()),
    "Write-down value with no reason, rules (%)": round(neg[neg.cause.isin(noreason)].abs_value.sum() / neg.abs_value.sum() * 100, 1),
    "Write-down value with no reason, after AI review (%)": round(neg[neg.ai_cause.isin(noreason)].abs_value.sum() / neg.abs_value.sum() * 100, 1),
}
pd.Series(S).to_csv(os.path.join(OUT, "ai_note_review_summary.csv"), header=["value"])
for k, v in S.items():
    print(f"{k}: {v}")
print(moves.sort_values("value_gbp", ascending=False).to_string())
