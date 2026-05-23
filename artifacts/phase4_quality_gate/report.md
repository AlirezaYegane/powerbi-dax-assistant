# Phase 4.3 — Generator Quality Gate

- Generated at UTC: `2026-05-23T05:11:27.580468+00:00`
- Total questions: **20**
- Generated successfully: **20**
- Validator passed: **20**
- First-try pass rate: **100.0%**
- Acceptance threshold: **80%**
- Gate passed: **True**

| # | Question | Intent | Confidence | Validation | Shape |
|---:|---|---|---:|---|---|
| 1 | Total sales overall | total_sales | 0.9 | PASS | single_row |
| 2 | Total sales by product category | sales_by_category | 0.95 | PASS | summarizecolumns |
| 3 | Top 10 customers by sales | top_customers_by_sales | 0.94 | PASS | topn |
| 4 | Sales by region | sales_by_region | 0.9 | PASS | summarizecolumns |
| 5 | Monthly sales trend for 2023 | monthly_sales_trend | 0.9 | PASS | summarizecolumns |
| 6 | Year-over-year sales growth | sales_yoy_percent | 0.93 | PASS | single_row |
| 7 | Gross margin % by category | gross_margin_percent_by_category | 0.94 | PASS | summarizecolumns |
| 8 | Average order value by region | average_order_value_by_region_or_store | 0.92 | PASS | summarizecolumns |
| 9 | Number of distinct customers | customer_count | 0.95 | PASS | single_row |
| 10 | Top 5 products by quantity sold | top_products_by_quantity | 0.94 | PASS | topn |
| 11 | Sales YTD as of last month | sales_ytd | 0.9 | PASS | single_row |
| 12 | Which category has the highest margin %? | gross_margin_percent_by_category | 0.94 | PASS | summarizecolumns |
| 13 | Sales by store | sales_by_store | 0.9 | PASS | summarizecolumns |
| 14 | Quarterly sales for the last two years | quarterly_sales | 0.9 | PASS | summarizecolumns |
| 15 | Compare this year vs last year total sales | compare_this_year_vs_last_year | 0.88 | PASS | single_row |
| 16 | Bottom 10 products by sales | bottom_products_by_sales | 0.94 | PASS | topn |
| 17 | Sales contribution % by category | sales_contribution_by_category | 0.86 | PASS | summarizecolumns |
| 18 | Average sales per customer | average_sales_per_customer | 0.88 | PASS | single_row |
| 19 | Sales by category and region | sales_by_category_and_region | 0.9 | PASS | summarizecolumns |
| 20 | Highest sales month in 2023 | highest_sales_month | 0.9 | PASS | topn |

## Failed cases

No failed cases.