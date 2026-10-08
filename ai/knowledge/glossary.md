# Glossary

Business definitions, written so the AI can turn them into SQL. They match the dashboard's own
formulas (docs/BUILD_GUIDE.md section 10), so the AI and the dashboard give the same numbers.
Each entry starts with "## " and its name: tools/build_ai_index.py splits the file there, and the
lookup picks the 3-6 entries closest to each question. Keep each one short.

## Today, and the last N days
The data ends on last_sale_date in ai.data_dates: that day is "today". Never use CURRENT_DATE.
The last N days include today: sale_date > d.last_sale_date - N, with ai.data_dates d in FROM.
"Last week" = the last 7 days. "Yesterday" = d.last_sale_date - 1.

## This month, last month, a named month
Months are calendar months. This month: date_trunc('month', sale_date) = date_trunc('month', d.last_sale_date).
Last month: date_trunc('month', sale_date) = date_trunc('month', d.last_sale_date) - INTERVAL '1 month'.
A month named without a year ("in June") is in the same year as last_sale_date: to_char(sale_date, 'YYYY-MM') = '2026-06'.
The month of last_sale_date may have only a few days of data.

## One total, or a breakdown
Most questions want ONE number or ONE winner: "how much", "how many", "what share", "which ... the
most". Only split the answer by branch, month, supplier, product or type when the question asks
for it ("each", "per", "by branch", "for every", "list", "rank", "compare", "trend").

## Months, weeks and trends over time
"Each month", "trend", "over time": GROUP BY to_char(sale_date, 'YYYY-MM') AS month, ORDER BY month.
Month-by-month changes are ready-made in ai.product_months (per product) and ai.branch_months (per
branch), with the month before and the % change; use full_month to skip a part month.
Weeks start on Monday: date_trunc('week', sale_date)::date AS week.
Weekday names: to_char(sale_date, 'FMDay').

## Revenue, number of sales and average sale
Revenue = SUM(revenue). Number of sales (receipts) = COUNT(*) FROM ai.sales.
Average sale, average basket or average receipt value = AVG(revenue) FROM ai.sales.
Use ai.sales for totals by branch, day, payment method or customer; use ai.sale_lines when the
question is about products or categories (both give the same total).

## Gross profit and margin
Gross profit = SUM(profit) FROM ai.sale_lines (revenue minus the cost of the stock sold).
Margin (gross margin) as a percentage = 100 * SUM(profit) / SUM(revenue).
Cost of goods sold = SUM(cost) FROM ai.sale_lines.

## Best, top, most, worst
Unless the question says otherwise: "best", "top", "biggest", "sells the most", "makes the most
money" = highest revenue (KES). "Most profitable" or "makes the most profit" = highest SUM(profit).
"Most popular" or "most units" = highest SUM(quantity). "Worst" = lowest of the same measure.
Return the measure in a clearly named column (e.g. revenue), so the answer can say which one it used.

## Medicine names and strengths
Products are named with their strength, e.g. 'Paracetamol 500mg'. A medicine named without a
strength ("paracetamol", "amoxicillin") means every strength: use generic_name, e.g.
generic_name = 'Paracetamol' (join ai.sale_lines to ai.products on product). Use exact product
names from the names list when one is given.

## Change, growth and comparisons between periods
Percentage change = 100 * (this period / previous period - 1), where the previous period has the
same length and ends just before this one. Example: the last 30 days are sale_date > d.last_sale_date - 30;
the 30 days before are sale_date > d.last_sale_date - 60 AND sale_date <= d.last_sale_date - 30.
Use SUM(revenue) FILTER (WHERE ...) to put both periods in one query.

## Share, percentage of total
A share or percentage of a total = 100 * part / total, e.g.
100.0 * COUNT(*) FILTER (WHERE payment_method = 'CASH') / COUNT(*) for a share of sales,
100 * SUM(revenue) FILTER (WHERE ...) / SUM(revenue) for a share of revenue. Use 100.0 so whole
numbers aren't rounded down.

## Payment methods, paid now and paid later
payment_method is 'MPESA', 'CASH', 'CARD', 'INSURANCE' or 'CREDIT'. Paid now (at the till):
MPESA, CASH, CARD. Paid later: INSURANCE and CREDIT. "M-Pesa" in a question = 'MPESA'.

## Customers
Only sales with a customer record have a customer_id; the rest are anonymous (customer_id IS NULL).
Number of customers = COUNT(DISTINCT customer_id). customer_type is 'WALKIN', 'REGULAR' or
'CORPORATE' (NULL for anonymous sales). Customer names are not available.
Average spend PER CUSTOMER = SUM(revenue) / COUNT(DISTINCT customer_id); AVG(revenue) is the average
SALE, which is different. A share of revenue from a customer type uses revenue, not customer counts.
A returning customer bought in both periods being compared.

## Busy times
"Busiest" = most sales: COUNT(*) FROM ai.sales. By hour: GROUP BY sale_hour (0-23, shop time;
the shops open 08:00 to 20:00). By weekday: GROUP BY to_char(sale_date, 'FMDay').

## Stock on hand and stock value
ai.stock is the stock on the shelves now. Stock value = SUM(stock_value) (KES at cost).
Units = SUM(units_on_hand). Out of stock at a branch: the product's units_on_hand add up to 0.

## Days of stock, running low, overstocked
Days of stock for a product at a branch = units on hand / units sold per day, where units sold per
day = SUM(quantity) over the last 90 days / 90 (from ai.sale_lines). Running low: under 30 days.
Overstocked: over 90 days. Heavily overstocked: over 180 days. Not selling: no sales in the last 90 days.

## Expiry
Expired: expiry_date < d.last_sale_date. Expiring in the next N days:
expiry_date BETWEEN d.last_sale_date AND d.last_sale_date + N. Value expiring = SUM(stock_value).
Count only batches that still have stock (units_on_hand > 0).

## Stock loss and stock counts
From ai.stock_count_results. Stock missing (lost) = SUM(value_missing). Found = SUM(value_found).
Net loss = SUM(value_missing) - SUM(value_found); SUM(value_change) is the same thing with the sign
reversed (negative = net loss). Loss rate = 100 * missing / cost of goods sold (SUM(cost) from
ai.sale_lines) for the same branch and period. Shrinkage = reason 'SHRINKAGE'.

## Supplier spend and fill rate
Spend = SUM(amount) FROM ai.purchases (by ordered_on for a period).
Fill rate (order filled) = 100 * SUM(units_received) / SUM(units_ordered).
Average price paid = SUM(amount) / SUM(units_received).

## Supplier deliveries: on time and late
From ai.deliveries. On time = days_late <= 0; late = days_late > 0.
On-time rate = 100.0 * COUNT(*) FILTER (WHERE days_late <= 0) / COUNT(*).
How late the late ones were = AVG(days_late) FILTER (WHERE days_late > 0).
Partial delivery = status 'PARTIAL'.

## Shelf life on arrival
shelf_life_days in ai.purchases = days left before expiry when stock arrived. Short-dated = under
180 days.

## Transfers between branches
ai.transfer_summary has one row per transfer: count transfers with COUNT(*) from it, and average
the time to arrive with AVG(hours_to_arrive) from it. ai.transfers has one row per product moved
(use it for which products moved). Value moved = SUM(value). A route is from_branch to to_branch.

## Prescription and over-the-counter
prescription_only = true for prescription medicines, false for over-the-counter.
