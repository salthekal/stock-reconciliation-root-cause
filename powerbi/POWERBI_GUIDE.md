# Power BI report: Stock loss control (about 2 hours)

## 1. Load (Home > Get data > Text/CSV)

`outputs/stock_adjustments.csv` (fact_adjustments), `sku_profile.csv` (dim_sku), `returns_by_market.csv`, `monthly_trend.csv`, `count_plan.csv`, `lost_then_found.csv`.

Relationship: `dim_sku[StockCode]` 1 to many `fact_adjustments[StockCode]`. Add a date table on `fact_adjustments[InvoiceDate]`.

## 2. Measures (DAX)

```DAX
Written Down = - CALCULATE ( SUM ( fact_adjustments[value] ), fact_adjustments[Quantity] < 0 )
Added Back = CALCULATE ( SUM ( fact_adjustments[value] ), fact_adjustments[Quantity] > 0 )
No Reason % =
    DIVIDE ( CALCULATE ( COUNTROWS ( fact_adjustments ), fact_adjustments[cause] = "No reason recorded",
                         fact_adjustments[Quantity] < 0 ),
             CALCULATE ( COUNTROWS ( fact_adjustments ), fact_adjustments[Quantity] < 0 ) )
Sales = SUM ( dim_sku[sales_value] )
Write-down % of Sales = DIVIDE ( [Written Down], [Sales] )
Slow SKUs on Shelf = CALCULATE ( COUNTROWS ( dim_sku ), dim_sku[days_since_last_sale] > 180,
                                 dim_sku[handled_after_last_sale] = TRUE () )
```

## 3. Pages

1. **Losses by root cause:** bar of Written Down by cause; card for No Reason %; table of the latest adjustments with note, SKU and value.
2. **Where to count:** matrix of ABC × XYZ with Write-down % of Sales; the count plan table; top 20 SKUs by write-down value.
3. **Lost then found:** table from `lost_then_found` (units written down, found later, days to find).
4. **Returns and slow stock:** credit rate by market (highlight the Netherlands); slow SKUs by status with the Slow SKUs on Shelf card.

Save as `powerbi/Stock_Loss_Control.pbix` and export the pages to `outputs/charts/powerbi_page*.png`.
