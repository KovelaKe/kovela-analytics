# Table cards

One card per view the AI may use (the `ai` schema, built by db/ai_setup.sql). The AI reads these to
know what the data looks like. Each card starts with "## " and the view's name: tools/build_ai_index.py
splits the file there. Keep them short: every word is read by the model for every question.
Money is in KES. Times are already in the shop's local time.

## ai.data_dates
One row: the first and last day with sales. Treat last_sale_date as "today" (the data ends there).
- first_sale_date (date)
- last_sale_date (date): "today"

## ai.branches
One row per branch the person asking may see.
- branch_id: e.g. 'BR001'
- branch: short name, e.g. 'CBD'. Every other view uses this name.
- branch_full_name, town, county

## ai.products
One row per product. The catalogue is the same for every branch.
- product_id
- product: name with strength, e.g. 'Paracetamol 500mg'
- generic_name
- category: e.g. 'Analgesics', 'Antimalarials'
- dosage_form: 'Tablet', 'Capsule', 'Syrup', 'Suspension', 'Injection', 'Inhaler', 'Cream' or 'Ointment'
- strength, pack_unit
- prescription_only: true or false
- buying_price, selling_price: current price per unit, KES

## ai.sales
One row per sale (receipt). Use it for revenue, number of sales, average sale value, payment
methods, customer types and time of day.
- sale_id
- branch
- sold_at: date and time of the sale
- sale_date (date)
- sale_hour: 0 to 23
- customer_id: NULL when the sale has no customer record
- customer_type: 'WALKIN', 'REGULAR' or 'CORPORATE'; NULL when there's no customer record
- payment_method: 'MPESA', 'CASH', 'CARD', 'INSURANCE' or 'CREDIT' (insurance and credit are paid later)
- revenue: the receipt total, KES
- discount: KES

## ai.sale_lines
One row per product on a receipt. Use it for anything about products, categories, units sold,
cost or profit. Its revenue adds up to the same total as ai.sales.
- sale_id: the receipt (joins to ai.sales.sale_id)
- branch, sold_at, sale_date
- product, category, prescription_only
- quantity: units sold
- revenue: KES, after discount
- cost: KES, what the stock cost to buy
- profit: gross profit, KES (revenue minus cost)
- payment_method

## ai.stock
Stock on the shelves now: one row per batch per branch.
- branch, product, category
- batch_number
- expiry_date (date)
- units_on_hand
- unit_cost: KES per unit
- stock_value: KES at cost (units_on_hand times unit_cost)
- last_movement_at: when this stock last moved

## ai.stock_count_results
What the stock counts found missing or extra: one row per product per count.
- counted_on (date)
- branch, product, category
- reason: 'SHRINKAGE' or 'COUNT_DISCREPANCY'
- units_change: negative = missing, positive = found
- value_change: KES; negative = lost
- value_missing: KES lost (0 when stock was found)
- value_found: KES found (0 when stock was missing)

## ai.suppliers
One row per supplier.
- supplier, town, county
- payment_terms_days

## ai.purchases
One row per product line on a purchase order from a supplier.
- order_id
- branch, supplier
- ordered_on, expected_on, received_on (dates)
- product, category
- units_ordered, units_received
- unit_cost: KES per unit
- amount: KES spent (units_received times unit_cost)
- batch_number, expiry_date
- shelf_life_days: days left before expiry when it arrived

## ai.deliveries
One row per supplier delivery.
- delivery_id, order_id
- branch, supplier
- promised_on, delivered_on (dates)
- days_late: above 0 = late; 0 or below = on time
- units_ordered, units_delivered
- status: 'COMPLETE' or 'PARTIAL'

## ai.transfers
One row per product moved between branches.
- transfer_number: one transfer can have several rows
- from_branch, to_branch
- requested_at, dispatched_at, received_at
- hours_to_arrive: from the request to arrival
- product
- units_sent, units_received
- value: KES at cost
- status: e.g. 'RECEIVED' once it has arrived

## ai.product_months
One row per product per month, for every month in the data (a month with no sales shows 0). Use it
for month-by-month product trends: growth, falls, "N months in a row".
- month: 'YYYY-MM'
- product, category
- units, revenue, profit: that month (KES)
- revenue_month_before: the same product's revenue the month before (NULL in the first month)
- revenue_change_pct: the change from the month before, in % (negative = fell)
- full_month: true when the whole month is in the data (the last month may have only a few days)

## ai.branch_months
One row per branch per month. Use it for month-by-month branch trends.
- month: 'YYYY-MM'
- branch
- sales: number of receipts
- revenue, profit: that month (KES)
- revenue_month_before, revenue_change_pct, full_month: as in ai.product_months

## ai.transfer_summary
One row per transfer between branches (ai.transfers has one row per product moved). Use it to count
transfers, or to average how long they take.
- transfer_number
- from_branch, to_branch
- requested_at, received_at
- hours_to_arrive
- products: how many different products it carried
- units_sent, units_received
- value: KES at cost
- status
