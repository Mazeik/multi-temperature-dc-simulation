# Investigation diary

> A running log of how I investigated the data: my first intuition (as someone from process and quality, not warehousing), what the numbers showed, what they could not show, and how each idea would be tested. Entries are hypotheses until marked as confirmed. Numbers come from the 10% scale dataset (seed 42), so volumes are ~10% of the real scale.

> This is an English translation of [diario_de_analise.md](diario_de_analise.md), which is the original (written in Portuguese). Numbers use the English format (decimal point, comma for thousands). Currency is in Brazilian reais (R$); "R$ 1 mi" is R$ 1 million.

Each entry separates what was a hunch, what was evidence and what is still a hypothesis. Numbers come from the 10% scale dataset (seed 42), so volumes are ~10% of the real volume.

---

## 1. December 2025 OTIF fell because of lead time, not quantity

**My first idea:** not enough staff for the demand. It's what usually happens at a peak.

**What the data shows**
- December 2025 OTIF was 24.6%, and `on_time` fell to 40% (in other months it stays at ~98%). Almost all the delay is in the wait before picking: the time between the order coming in and being released rose from ~0.3 to ~1.7 days. The "released → shipped" stretch stayed fixed at 1 day.
- Average order (Mon to Sat): 2,524 lines/day in November, 3,046 on 8–21 Dec. Picking (PICK movements per day) rose from 2,448 to 2,710 and stopped there.
- From 19 Dec (the highest-volume day, 3,513 lines), 100% of orders ship late for 3 weeks. The queue only empties when volume drops, from ~8 Jan.
- There is no PICK in shift 1, so there was no extra shift at the peak. The split between shifts stayed the same (56% / 44%).

**What the data does not show:** how many pickers were scheduled. That number only exists as an assumption in `config/parameters.yaml`, not in the tables.

**Competing hypotheses**
1. Not enough staff (my first idea): consistent with the ceiling of ~2,700 PICK/day and no extra shift.
2. Replenishment that did not keep up with the peak: it stayed at ~50 movements/day while orders rose 20%, and the cut went from ~5% to 8–9%.
3. Equipment (reach trucks) or layout.

**How to test:** simulate in Phase 6 (SimPy) with more pickers and see whether the queue disappears; ask for the real schedule at the warehouse.

**Status:** plausible hypothesis, not confirmed.

---

## 2. Cut on 24–26 Dec: product shortage in dry goods, concentrated in one supplier

**First reading:** the 16 to 24% cut on those days looked like a consequence of the queue. The data says it is a separate problem.

**What the data shows**
- The cut rose only in dry goods: 27.2% on 24–26 Dec against 7.9% in the rest of December. Chilled (7.2%) and frozen (1.4%) stayed normal.
- Supplier 004 accounts for ~41 thousand of the ~66 thousand units cut on those 3 days (a 67% cut on its SKUs). Supplier 007 was also high (38%).
- Supplier 004 (SUP-004, dry, 51 SKUs of groceries, hygiene, drinks, breakfast items and biscuits, nominal lead time 6 days) has a chronic rejection: ~57% of pallets are rejected in every month from Nov 2024 to Oct 2026, with an average remaining shelf life of ~58%.
- The cut on its SKUs is high all the time (13% to 18% in Q4 2025, 48% in Feb 2026), against ~3% for the other suppliers. The 24–26 Dec peak is the highest point of a problem that already existed.

**Hypothesis:** since more than half of what 004 delivers is rejected at receiving, the DC is chronically out of its SKUs, and the Christmas peak exposed it.

**Open points:** why the remaining shelf life is low (manufacturer, transport, or the manufacturing date on the order?), and whether the stock of 004's SKUs ever reached zero or sat at another address.

**Status:** hypothesis, not confirmed.

> *Correction (23 Nov):* an earlier version of this entry said 004 had 0 rejections from Nov to Jan. That was wrong: the query used `supplier_id` 4 (which is Supplier 005) instead of `supplier_id` 3 (Supplier 004). The numbers above were redone with the correct identifier.

---

## 3. Supplier 004's 57% rejection: the problem may be in the criterion

**My first idea:** investigate the acceptance criterion. Does 70% remaining shelf life make sense for every product? What is the turnover of these SKUs? And why was the supplier chosen and kept with so much rejection? There must be a reason.

**What the data shows**
- The 70% rule is not applied uniformly. For every other dry supplier, no pallet with remaining life ≤ 70% was accepted. For 004, 5,290 pallets were accepted in that band (41% of those that arrived with ≤ 70%), and that share is similar at any dock, weekday, year and remaining-life band (from 40% to 70%). Nothing in the data explains *which* ones got through.
- The criterion is stricter than the registered minimum sale life. The 7,778 rejected dry pallets all had remaining life above the SKU's `min_sale_days` (which equals 25% of shelf life; the worst rejected pallet had 31.6%).
- Turnover is high. 004's SKUs sell ~229 units/day per SKU, against ~94 for the rest of dry (2.5 times). Its 51 SKUs (11% of dry) account for ~24% of the units demanded (my estimate).
- Why it was kept (hypothesis): it is the most punctual in dry (average delay 0.14 days against 1.31 days for the others) and has high volume. Unit cost is ~15% higher, with a proportional sale price (same margin).

**What the data does not show:** who authorized the pallets accepted below 70%, and why. The table has no approval or exception field.

**How to test:** ask at receiving whether there is an exception release; simulate in Phase 6 a per-SKU criterion (for example, based on turnover and `min_sale_days`) and measure the cut, the expiry loss and the risk of expiring in stock.

**Status:** plausible hypothesis, not confirmed. Point of attention: accepting less shelf life reduces stock-outs but increases the risk of expiry, so the decision needs both numbers.

---

## 4. Why Supplier 004 delivers with ~58% remaining shelf life

**My first idea:** if the 70% criterion may be wrong (entry 3), what is missing is why the product arrives "old". In my experience, sending old lots is usually a clean-out of the supplier's idle stock. A lack of FIFO control would be sporadic; being constant, it looks deliberate. If it is a price agreement, what decides it is the history with the customer: without many complaints it makes financial sense; with many, the gain on one side worsens the other.

**What the data shows**
- It is not transport or lead time. 004's nominal lead time (6 days) is shorter than the other dry suppliers' (average 8.3 days), and it is the most punctual (average delay 0.14 days against 1.31).
- The lot already leaves old. Lot age at arrival (arrival minus manufacturing) is 178 days on average for 004 (42% of shelf life used), against ~50 days (12%) for the other dry suppliers. Total lot life is the same (425 against 414 days).
- It is constant, not sporadic. Average age stays between 176 and 180 days in every half-year from 2024 to 2026, and 76% to 80% of pallets arrive with more than 90 days, against 11% for the other suppliers. 004's newest pallet (44 to 51 days) has the average age of the others. This supports the reading that it is deliberate.
- The customer no longer complains. Returns per 1,000 units shipped: 7.3 on 004's SKUs and 7.3 on the rest of dry. Returns for "short shelf life": 1.5 against 1.45. There is no sign of greater dissatisfaction with these products.
- But the cost shows up elsewhere. Write-off for expiry is 0.93 units per 1,000 shipped for 004, against 0.39 for the others (2.4 times), and the cut for product shortage is 22% over the 24 months against 5% for the rest of dry (entries 2 and 5).

**What the data does not show:** the supplier's shipping policy (FIFO or not), whether there is a maximum lot age in the contract, and the price actually charged per lot.

**How to test / possible action (5W2H):** ask for the manufacturing date on the purchase order; include in the contract a maximum lot age at dispatch (for example, 20% of shelf life); audit the supplier's stock; quantify the cut in R$ (lost revenue) against the price saving (entry 5).

**Status:** plausible hypothesis, consistent with the pattern of constantly old lots, not confirmed. Related to entries 2 and 3.

---

## 5. Is it worth keeping Supplier 004? The trade-off in R$

**My first idea:** if management keeps the supplier despite so much rejection, the trade-off should pay off. But it may not, and management may simply not have seen it yet.

**Assumptions (these are estimates):** values from the dataset at 10% scale (multiply by ~10 for the full scale, linearly); period of 24 months (Nov 2024 to Oct 2026); the "excess cut" is the difference between 004's cut (22.3%) and that of the rest of dry (5.3%, which already includes Supplier 007, also high), and is treated as lost sales (upper bound), because some customers may buy later or accept a substitute; margin = price − registered unit cost.

**What the data shows**

| 24 months (10% dataset) | Supplier 004 | Rest of dry |
|---|---|---|
| SKUs | 51 | 398 |
| Cut | 22.3% | 5.3% |
| Revenue shipped | R$ 70.0 mi | R$ 204.3 mi |
| Margin generated | R$ 22.3 mi (31.9%) | R$ 62.2 mi (30.4%) |

- Keeping it pays off in absolute terms. 004 generates R$ 22.3 mi of margin in 24 months, with a slightly higher percentage margin than the others. Dropping it with no substitute would lose that value. The supplier is also the most punctual.
- But it is leaving money on the table. The excess cut is ~1.46 million units, which represents R$ 16.5 mi of revenue and R$ 5.0 mi of margin in 24 months (about R$ 2.5 mi a year in the dataset; ~R$ 25 mi a year at full scale, as an order of magnitude). That equals ~23% of 004's current margin.
- Expiry write-off is small next to that. The excess over the others' rate is ~3.5 thousand units, or R$ 13.6 thousand in the dataset. The argument that "old lots expire in stock" is weak; the real cost of the old lot is the rejection and the cut.
- The price premium is irregular. 004's unit cost by category, compared with the others: Hygiene and Cleaning +38%, Breakfast and Cereals +23%, Drinks +8%, Groceries +1%, Biscuits and Sweets −4%. There is no discount that compensates for the old lot; this weakens the "price agreement" hypothesis.

**What the data does not show:** the price of an alternative supplier for these SKUs, the cost of handling and returning the rejected pallets, and whether the cut really becomes lost sales.

**Reading:** management probably did not err in keeping the supplier, but may be failing to capture part of the gain by not treating rejection and cut as a cost of the supplier.

**Scenarios (margin recovered in 24 months, 10% dataset):** recovering 25% of the excess cut = R$ 1.3 mi; 50% = R$ 2.5 mi; 75% = R$ 3.8 mi. The levers are (a) a per-SKU acceptance criterion, based on turnover and `min_sale_days`; (b) a maximum lot age at dispatch, in the contract; (c) a secondary supplier for the highest-turnover SKUs.

**My proposal (as a logistics analyst):** strengthen the relationship with the supplier. One of the foundations of supply chain is partnership with suppliers, so I would propose getting closer to 004 to work together and reduce the 22% cut. Take to the conversation the rejection data, the cost for both sides and an agreement on lot age.

**Status:** financial analysis supported by the data, with the assumptions above; the cause (stock clean-out) is still not confirmed. The partnership proposal is a recommendation to validate with management.

Full action plan and conversation script for the supplier: [docs/plano_fornecedor_004.md](plano_fornecedor_004.md).

---

## 6. How to reduce shortage in dry goods without increasing expiry

**My first idea:** accepting an older lot only makes sense if the product turns over fast, and not only in the DC: I need to know from sales and from the customer how long the product stays on their shelf. Otherwise I just "throw the bomb forward": the product expires at the customer's and becomes a return. If turnover is also fast at the customer, I would propose lowering the 70% criterion for those products.

**How I improved the idea:** break the supplier down by item. Which are the oldest? What is the impact of each (ABC curve)? Can the worst items be swapped to other suppliers while keeping the best?

**What the data shows** (51 items of 004, 24 months, 10% dataset; full table in [reports/abc_fornecedor004.csv](../reports/abc_fornecedor004.csv))

| Class (margin in R$) | Items | Margin | Cut |
|---|---|---|---|
| A | 6 | R$ 17.6 mi (79%) | 18.7% |
| B | 11 | R$ 3.5 mi | 32.8% |
| C | 34 | R$ 1.15 mi (5%) | 32.8% |

- A single item (SKU000447) accounts for 46% of the supplier's margin.
- There is no "worst" item in age or rejection. Average remaining life at arrival stays between 57% and 62% for every item; rejection has a median of 58% (from 36% to 69%). The more rejection, the more cut (correlation 0.81): the problem belongs to the whole supplier, not a few items.
- The 70% rule does not separate old from new. Accepted loads arrive with 58.8% remaining life; rejected ones with 57.6%. 90% of the accepted ones were below 70%, and of the loads below 70% about 40% get through. This points to inconsistent application, which matches the lack of a record of who authorizes (entry 3).
- In days, the age changes a lot. Items with 180 days of shelf life arrive ~76 days after manufacturing (104 remaining); items of 720 to 1,080 days (hygiene and cleaning) arrive ~368 days after manufacturing (506 remaining). A rule in percentage rejects products that still have more than a year of shelf life.

**What the data does not show:** the products' turnover at the customer and their shelf time there; whether another supplier has an equivalent product (each item has a single supplier in the registry).

**Checks and assumptions:** total margin (R$ 22.31 mi) and the cut (22.3%) match entry 5. The margin uses current registry price and cost (estimate). Two items have no category (SKU000212 and SKU000312) and three are discontinued; they were kept and flagged.

**Reading and next steps:**
1. Protect the 6 A items: a rule based on remaining days (not only %) and a record of who authorizes exceptions.
2. Review the 70% criterion by product, only where turnover is fast in the DC and at the customer (customer data comes from sales).
3. The C items (R$ 1.15 mi, 33% cut) are candidates to change supplier, if sales confirms there is an equivalent.
4. Test the per-product criterion in the simulation (Phase 6), measuring cut, expired goods and occupancy.

**Status:** analysis supported by the data; the reading about inconsistent application of the rule should be confirmed with receiving. The proposals are recommendations to validate with management.

---

## 7. Why 004's most important item ran out of stock at Christmas

**Question:** in the 24–26 Dec cut in dry goods, was the stock somewhere else and not found, or did it really run out?

**My first idea:** it seemed strange to me that a warehouse would make such a basic mistake, so I would first check that the stock was not in another location. Then I would investigate whether the lot that arrived was damaged or something ordinary, and why an "old" lot arrived so close to a peak date. I would propose an exception to the rule on peak dates for these items: they are consumed almost immediately (between Christmas and New Year), so there is no need to follow the rule exactly as written. I would meet the department that manages what is accepted and rejected (probably quality) to set up an exception regime.

**What the data shows** (SKU000447, 004's largest item, margin R$ 10.2 mi; 10% dataset)
- 004's stock fell 75% before Christmas (118 thousand units on 10 Dec to 29 thousand on 28 Dec), while the rest of dry stayed stable. On 24 Dec, 19 of 004's 48 items were out of stock (40%), against 11% for the rest of dry. The cut followed the stock: 64.5% on the zeroed items, 51.4% on those with up to 500 units, 0% on those with 500 to 5,000.
- There was no hidden stock. Only one lot existed in stock; from 1 Dec to 5 Jan there is only picking (PICK) and put-away (PUTAWAY), with no relocation, adjustment, write-off or recall. Stock went from 17.6 thousand (23 Dec) to 5.8 thousand (24 Dec) and zero from 25 to 28 Dec; the picking on the 25th took exactly the remaining 5,820 units. The item's cycle counts (4 Dec and 10 Jan) matched the system, but neither is from Christmas week.
- Cause: the 23 Dec load was rejected in full. Order 42381, 35,328 units (~3 days of sales at the peak), arrived on time and was rejected for shelf life (45.2% remaining). There was ~1.6 days of sales in stock and the next order only arrived on 29 Dec. The item's cut was 65% on the 24th and ~100% on the 25th and 26th.
- The load was still sellable: 45.2% of 180 days is ~81 days of shelf life, against the item's 45-day minimum for sale.
- It was not damage or an unusual lot. The reason was only shelf life, with no damage write-off in the period. Among the item's 105 orders, the 23 Dec load was the 3rd oldest (average 58.2%; range 41.2% to 72.0%), but the two oldest (41.2% and 43.6%) were accepted in Jul and Aug 2026, and one of 46.4% too; one of 47.1% was rejected. The rule is not applied consistently (reinforces entries 3 and 6).
- Hypothesis (to confirm in Phase 4): each December order covered only 3 to 3.5 days of sales at the peak, with 6 to 8 days between order and arrival.

**Reading and next steps:**
1. It was not a warehouse mistake, it was a rule decision: the acceptance criterion does not consider stock cover or the peak date.
2. An exception regime on peak dates and when cover is below a few days (define the rule with quality, including who authorizes and how to record it).
3. Ask the supplier why it sends an older lot close to the peak ([Supplier 004 plan](plano_fornecedor_004.md)).
4. Measure in the simulation (Phase 6) the gain of the exception regime: cut avoided against the risk of expiry.

**Limits:** daily stock comes from the system; the sparse counts do not confirm the physical stock in Christmas week.

---

## 8. Supplier 007: chronic delay and the cost of raising safety stock

**Question:** 007 also had a high cut on 24–26 Dec (38.4%). What is the cause, and is it worth raising safety stock?

**My first idea:** I would study the scenario of raising safety stock, looking at (1) the cost with the supplier, (2) the increase in storage cost and whether there is space to store, and (3) the item's turnover: would storing more leave product idle and generate expiry? Then I would compare: is the cost of raising safety stock, with those details, higher or lower than the cost of the cut?

**What the data shows** (Supplier 007 = `supplier_id` 6, 62 items, 60 active; 10% dataset)

| | Supplier 004 | Supplier 007 |
|---|---|---|
| Rejected loads | 57% | 0.1% |
| Lot age at arrival | 178 days | 49 days |
| Average delivery delay | 0.14 days | 6.4 days |
| Cut over 24 months | 22.3% | 16.3% |

- The rest of dry (without 004 and 007) has a cut of 3.2% over 24 months. Note: the "5.3% for the rest of dry" in entries 2 and 5 includes 007; without 004 and 007 the number is 3.2%.
- The problem is lead time, not shelf life. 81% of 007's orders arrive late (SUP-009 has a similar pattern, 80% and 5.1 days, to look at later). The delay shows up over the 24 months (average 5 to 7 days; from 8 days early to 30 days late). The agreed lead time is 9 days; in the base year (Nov 25 to Oct 26) the real one was 15.0 days on average, standard deviation 6.7, p95 26 (rest of dry: 8.6 days, standard deviation 2.9).
- 007's cut is not just Christmas: it stays between 6% and 33% in every month (Dec 25: 19.7%), against 1% to 7% for the rest of dry. On 24 to 26 Dec it was 38.4%.
- The cut follows the stock, as with 004: on 24 Dec, 17 of the 60 items were out of stock (82% cut); items with up to 500 units, 63%; with 500 to 5,000, 3%; above 5,000, 0%.
- 007's margin: R$ 9.6 mi over 24 months.

Safety stock scenario (60 active items, base year, 95% service level; script in [src/scenario_safety_stock_supplier007.py](../src/scenario_safety_stock_supplier007.py), result in [reports/ss_fornecedor007.csv](../reports/ss_fornecedor007.csv))
- Model (assumptions, these are estimates): current planning is treated as if it used a 9-day lead time with no variation (that data is not in the records). The required safety stock uses the real lead time (mean and standard deviation) and the variation of daily demand (ordered demand, not picked). Formulas: nominal = z × demand standard deviation × √9; real = z × √(mean lead time × demand variance + mean demand² × lead time variance); z = 1.28 (90%), 1.65 (95%) and 2.05 (98%). Increase = real − nominal.
- Costs (`parameters.yaml`): capital tied up at 15% a year; space at R$ 344 per pallet position a year (dry rent × area ÷ positions); no change in supplier price.
- Benefit (upper bound): margin of the cut above 3.2% (the level of the rest of dry), assuming all cut becomes lost sales and that stock eliminates it.

| Service level | Increase (units) | Pallets | Capital | Cost/year (capital + space) | Max. benefit/year | Cost ÷ benefit |
|---|---|---|---|---|---|---|
| 90% | 40,391 | 95 | R$ 239 thousand | R$ 69 thousand | R$ 851 thousand | 8% |
| 95% | 52,066 | 107 | R$ 309 thousand | R$ 83 thousand | R$ 851 thousand | 10% |
| 98% | 64,689 | 123 | R$ 383 thousand | R$ 100 thousand | R$ 851 thousand | 12% |

- Space: on average ~374 positions are free in dry, but not at the peaks: days with overflow would go from 5 to 54 in the year (+107 pallets). Raising only where it is worth most (18 items with 80% of the benefit) is +44 pallets, a cost of R$ 50 thousand a year against R$ 675 thousand of benefit, and 14 days of overflow.
- Turnover and expiry: no item is at risk. Median cover is ~14 days (maximum 62), against a sales window of 111 to 227 days (shelf life × remaining life at arrival − minimum sale life). 007 delivers fresh product.
- Sensitivity: if the order point also covers the 6-day difference in mean lead time (15 − 9), the increase rises to ~89 thousand units, 151 pallets and R$ 131 thousand a year; it still pays off, but weighs more on space (73 days of overflow).
- Answer to the question: raising safety stock costs about 10% of what the cut loses; the limit is space at the peaks, not money or expiry.

Check: the 60 active items were included; the base-year cut (15.8%) is consistent with the 24-month one (16.3%); no item with empty data. Values at 10% scale (multiply by ~10, linearly, for full scale). Not modeled: cost of overflow, change in freight and the possible cost of larger orders.

**Reading and next steps:**
1. 007 should be handled for punctuality (and planned with the real lead time), not for lot quality.
2. Raise safety stock in a targeted way (items that concentrate the benefit) and talk to 007 about punctuality.
3. Look at SUP-009 (similar delay pattern).
4. Validate in Phase 4 (order point) and Phase 6 (simulation).

**Status:** estimate supported by the data, with the assumptions above; the cause of the supplier's delay is not in the data.

---

## 9. Supplier 014 (chilled): the same problem as 004 in short-life product

**Question:** 014 rejects 55% of loads in chilled. Is it a cold problem, a lead time problem or a lot age problem, and what to do?

**My first idea:** with short-life product it is more complicated to change the acceptance rules, but it may be possible. First, I want to understand whether the supplier can ship within 2 days of production, that is, whether the product can reach the warehouse with more shelf life. I would think about that first, before touching the rule. The exception regime would already cover this product, but then there would have to be too many exceptions.

**What the data shows** (Supplier 014 = `supplier_id` 13, 5 active items, 2,099 loads; 10% dataset)

| | Supplier 014 | Rest of chilled |
|---|---|---|
| Rejected loads | 54.9% | 0% |
| Remaining shelf life at arrival | 58% | 88% |
| Average lot age at arrival | ~23 days (42% of life) | ~5 days (12%) |
| Average truck temperature | 3.17 °C | 3.14 °C |
| Dock exposure (min) | 15.7 | 23.3 |
| Average delivery delay | 0.16 days | 0.61 days |
| Cut over 24 months | 38.6% | 2.9% |
| Cut on 24 to 26 Dec | 47.5% | 5.6% |

- It is not cold or punctuality. All 1,153 rejections were for shelf life.
- Items (shelf life): juice SKU000506 (21 days, concentrates the margin, 40.6% cut), dairy SKU000468 (30), dairy SKU000471 and SKU000522 (60) and cold cuts SKU000477 (90).
- The rejected ones were still sellable: all had more days of shelf life than the minimum for sale (in the juice, ~12 days against 6).
- The 70% rule does not separate old from new: accepted loads arrive with 58.7% and rejected ones with 57.9% remaining life; 87% of the accepted were below 70%; of the loads below 70%, 42% get through. Only ~7% of orders meet the 70% criterion today, but 45% of loads are accepted (946 of 2,099; different units, order and load), another sign of inconsistent application.
- Stock at Christmas: 108 units on 24 Dec, with 3 of the 5 items at zero.
- Money (estimate, upper bound): 014's margin of R$ 1.60 mi over 24 months; the excess cut (above 2.9%) costs ~R$ 0.9 mi, about 56% of the supplier's own margin (for 004 it was 23%).
- The cause is before transport: the lot was made before the order was placed (on average 4.5 days before for the juice and 33.5 days before for the cold cuts, by item). The supplier ships idle stock, and transport takes ~4 days (4.1 to 4.2 for all items).

Calculation of the proposal (order of magnitude, to confirm): the maximum lot age to pass the 70% is 30% of shelf life: juice 6.3 days, 30-day dairy 9, 60-day dairy 18, cold cuts 27. With shipping within 2 days of production and ~4 days of transport, the lot would arrive at ~6 days and pass for every item (in the juice, narrowly). Just cutting 2 days from the current age would make only 22% of orders pass; the gain comes from the supplier shipping freshly made product.

This must be agreed with the supplier. The data does not say whether 014 can produce to order or ship within 2 days of production; today it ships stock produced weeks earlier. It is a condition to negotiate (maximum time between production and shipping, by item), not an assumption. The 004 plan can use the same argument: the lot arrives with 42% of its life used, the others arrive with 12%.

**Reading and next steps:**
1. First, talk to 014 about shipping within 2 days of production (an agreement to close with the supplier; it includes capacity, cost and freight).
2. Only then touch the acceptance rule. In short-life product the exception regime would cover almost every load, so fixing it at the source is more solid.
3. If the rule is adjusted, use remaining days per item (minimum for sale plus a margin), not only a percentage.
4. Find out from sales the shelf time at the customer (chilled expires fast).
5. Measure in the simulation (Phase 6) the cut avoided against the risk of expiry.

**Limits:** 014 has only 5 items and R$ 1.6 mi of margin; its price has no discount that compensates (dairy costs on average R$ 8.74 against R$ 5.76 for the others, but they are different items, so no conclusion can be drawn). The ~4-day transport is what is observed in the data.

---

## 10. Why cold-chain loss shot up in January 2026

**Question:** cold-chain loss in Jan 2026 was 9.84% of shipped goods, against ~1% in other months. What happened?

**My first idea:** first I would check the maintenance and dock temperature records, because it is not normal for loss to rise that much. But it is strange that it was only a part: if the dock or cooling had failed, I would expect to lose everything or almost everything. So I would also talk to the suppliers, to find out whether something happened on their side.

I also suggest to Quality a pilot with the 7 cold-chain suppliers: measure the temperature when opening the truck, before unloading, with the tolerance defined by Quality. Outside the tolerance, do a more detailed inspection or return the load. If this check already exists, the point is to make sure it is followed.

**What the data shows** (10% dataset, values at cost):
- Cold-chain loss in Jan 26: 216,109 units, R$ 2.30 million, against about R$ 0.23 million in a typical month (median). The 9.84% divides the loss by everything shipped, including dry; over cold goods shipped alone it is 26%.
- Among loads received from 5 to 20 Jan, 453 of 1,181 cold pallets were lost (R$ 2.21 million, 126 products). Chilled: 34 in every 100 (rest of the period: 1). Frozen: 44 in every 100 (rest: 8). The write-off usually comes the next day, almost always the whole pallet.
- Time out of the cold at the dock (median): 47 to 54 min, against 18 to 21. But time does not explain everything: with up to 20 min, 16% were lost in the window against 0.3% outside it.
- Partial loss inside the same truck (5 to 18 Jan): of 70 trucks with 4 pallets or more, 68 lost only a part, 1 everything and 1 nothing.
- The loss rose across all 7 cold-chain suppliers; for 6 it went above 37 in every 100 pallets and the other stayed at 24 (only 17 pallets). A single supplier does not explain it.
- In chilled, loads that arrived between 4 and 8 °C lost 41 to 50 in every 100, against 26 to 36 for the colder ones. In frozen there is no clear pattern.

On the pilot proposal:
- The check is already planned in [POP-01](sops/POP-01_recebimento_refrigerado.md): frozen accepts up to -18 °C, quarantine from -18 to -15, rejection above -15; chilled accepts from 0 to 8 °C. What remains is to confirm it is followed.
- In the data there is no cold load rejected for temperature over the 24 months, and about 1 in every 6 frozen pallets entered above -18 °C.
- On its own, the check would not have prevented January's loss: the loads were below the rejection limit. It is worth measuring the product temperature too, not only the truck's.

**Hypothesis (not confirmed):** something failed at receiving in those two weeks (dock refrigeration or an open door, for example), and the delay made the effect worse. The data has no temperature of the dock, the chambers or the product.

**Next steps:**
1. Temperature and maintenance records of the dock, hour by hour.
2. Find out how it is decided that a pallet is lost.
3. Product temperature when leaving the supplier and on arrival.
4. Verification pilot with Quality.
5. Follow POP-01's maximum dock time.

---

## 11. Pallets outside the rack even with free slots

**Question:** on about 1 in every 5 days there is a pallet outside the rack, and some days go above 100% of capacity. Why?

**My first idea:** first I would try to understand with the area manager why there are pallets on the floor even with space in the racks. The most obvious answer would be that the empty places are reserved for another SKU, which is about to arrive or has more space planned than it needs. That explains only part: days above 100% point to an error in purchase scheduling or demand forecasting. I would check three points: the manager, the demand forecast, and the order schedule compared with the forecast.

**What the data shows** (10% dataset, 731 days):
- Days with a pallet outside the rack: dry 137, chilled 175, frozen 134. Above 100% of capacity: 36, 12 and 22.
- On those days the racks were not full (median: dry 92%, chilled 82%, frozen 89%).
- Pick addresses have a fixed product; reserve addresses do not (each received from 8 to 65 products in 24 months).
- Empty slots at the end of the day (median, reserve / pick / pallets outside): dry 87 / 22 / 53; chilled 42 / 3 / 14; frozen 21 / 0 / 10.
- When a pallet was stored outside, there was already enough reserve the night before in 81% of cases in dry, 94% in chilled and 90% in frozen.
- 91% of the pallets stored outside return to the rack, usually the next day.
- Purchases, in dry: in Aug 25, 1,869 pallets arrived for 1,365 pallets ordered by customers (a purchase of 1,980 against a monthly average of 1,566), with stable supplier delay. Sep 25 had 15 days above 100%. Apr 25 had a similar surplus without passing 100%, because the warehouse was emptier.

What I revised: I thought warehouses like this separated space by SKU. Here that only holds for picking, so a slot reserved for another product does not explain most of the pallets outside.

**What the data does not show:** the reason a pallet stays outside and the demand forecast (the database keeps neither). I would consider lack of time or staff to store it; in my experience, that justification sometimes hides a method problem, so I would measure before concluding.

**Next steps (5W2H):**

| Item | Plan |
|---|---|
| What | Record the reason for each pallet left outside the rack |
| Why | There is a free slot and the pallet stays outside anyway |
| Where | Dry, chilled and frozen |
| When | Every shift, for 2 weeks |
| Who | Area leader |
| How | Mark "no slot", "slot of another product", "lack of time or person" or "other" |
| How much | Simple spreadsheet, no investment (only the team's time; estimate) |

In addition: before releasing a purchase, compare what will arrive with the free places.

---

## 12. Inventory accuracy: where the system and the shelf do not match

**Question:** in 4,431 counts, 179 did not match (4.0%). Where are the errors and why do they happen?

**My first idea:** first of all, we need to know how the count is done (by blocks or shelves) and where the errors are; if it is not by areas, I recommend planning a count by areas to locate the problem. For a product found out of place, I would check where it should be: in the same aisle, in another place or in another sector.

**What the data shows** (10% dataset, 24 months):
- Recorded reasons: count error 114, product found where it was not expected 49, stored in the wrong place 11, not found 5.
- The count is by address, about 7 a day, spread out, and not by blocks.
- In dry, aisle 2 has 5.8 differences per 100 counts, against 3.2 in aisle 1. The stretch of positions 12 to 22 reaches 8.6 (25 in 292, a small sample).
- The 49 products found out of place were all from the same sector; 19 came from another aisle. In aisle 2 of dry, 19 of the 31 were from aisle 1. (The origin address was deduced from the correction made by the system on the same day.)
- Of 84,743 pallets stored in reserve, 791 had the address corrected afterwards (0.9%).
- The rate is 2.0% on shift 2 against 0.65% on shift 1. One of the four operators accounts for 520 of the 791 cases (2.4% against about 0.4% for the others), across the three sectors.

On the operator: the concentration does not prove fault by the person. It may be training, equipment, handheld scanner or the type of task they receive. The work must be observed before concluding.

**My proposal:** counting and storing are distinct activities, but the solution is relatively simple: at the end of the count, whoever counts fills in an observations form, sent to the area manager, who analyzes the problems and acts to prevent recurrence. I believe the storing error comes from failures in the information that reaches the team. I recommend a daily checklist, delivered at the start of the shift, with what will arrive and where it will be stored. If possible, identify each street with a color, repeated on the checklist.

**What the data does not show:** the cause of the error, the information the team receives and how corrections made outside the count are discovered.

**Next steps:**
1. Count at once positions 12 to 22 of aisle 2 in dry (about 130 addresses, estimate) and a comparison stretch in aisle 1.
2. A form with fixed fields (where it was found, where it should be, product, date, shift), also used by those who pick orders, with an answer from the manager within a week.
3. Pilot of the color checklist on shift 2, comparing before and after.
4. Observe the work and reinforce training on the storing procedure.
5. Evaluate reading the address code when storing, with a system alert if it is wrong.

---

## 13. Supplier 009: the agreed lead time is not the real lead time

**Question:** 009 is late on 80 of every 100 orders. What to do?

**My first idea:** the agreed lead time of 7 days does not reflect the supplier's real process, of about 12 days: delay is the rule, not the exception. I would adjust safety stock to reality and, in parallel, start work with the supplier to reduce the delivery time.

**What the data shows** (Supplier 009 = `supplier_id` 8, dry, 24 items; 10% dataset, 24 months):
- Agreed lead time 7 days; real 12.1 on average. In no month was the average near 7 (from 10.6 to 15.3).
- No load rejected. Of every 100 units ordered by customers, 18 are not delivered (for the rest of dry, without 004, 007 and 009, about 2).
- 98% of the undelivered units were ordered when the item was out of stock.
- Margin of the supplier's items (price minus cost): R$ 3.2 mi.

**Test of the idea** (base year Nov 25 to Oct 26; estimates):
- Planning with a fixed 12 days is not enough: only 54 of every 100 orders arrive within 12 days; for 95, it takes 21 days.

| Planning | Safety stock (units) | Cost per year |
|---|---|---|
| 7 days (assumption of current planning) | 5,949 | reference |
| 12 fixed days | 7,790 | + R$ 10 thousand |
| 12 days with the variation | 18,091 | + R$ 26 thousand |
| Target: 12 days, varying by half | 11,410 | + R$ 16 thousand |
| Target: 9 days, varying by half | 10,645 | + R$ 15 thousand |

- The scenario with variation requires about R$ 85 thousand more in stock; the maximum benefit is R$ 333 thousand of margin a year. No item ended up at risk of expiry.
- Assumptions: target of not running out 95% of the time; cost of capital of 15% a year; static calculation, not yet simulated.

**Proposal (5W2H):**
- What: adjust safety stock and work on lead time and regularity with the supplier.
- Why: reduce the product shortage caused by delays.
- Who: PCP/stock (adjustment) and Purchasing (supplier).
- Where: planning parameters and a meeting with the supplier.
- When (suggestion): immediate adjustment; meeting within 2 weeks; monthly follow-up.
- How: show the history, understand the cause of the delay and agree on a maximum lead time and variation. Since the calculated reserve is almost double the current average stock, the increase should be done in stages, starting with the items that run short most, and reviewed as the supplier regularizes the lead time.
- How much (estimate): about R$ 85 thousand in stock and R$ 26 thousand a year.

**What the data does not show:** why the registered lead time is 7 days and what causes the supplier's delay.

---

## 14. The 70% rule: why redesign the acceptance rule

**Question:** is the 70% shelf-life rule working? And why does 004 not send newer products?

**My first idea:** the 70% rule seems arbitrary to me and needs to be redesigned, not just because of the age of 004's products, but because it created other problems that contributed to the company billing less than it could. I propose separate criteria for dry, chilled and frozen, considering each item's turnover. In parallel, I would agree with the supplier on sending products with more remaining shelf life, with a target to study with Quality and Purchasing (80% as an initial reference).

The problems tied to the rule (10% dataset, 24 months):
- Unserved sales (maximum value): R$ 21.3 mi on 004's items and R$ 3.0 mi on 014's (chilled), the two suppliers with more than half of pallets rejected.
- Inconsistent application: of the accepted pallets, 90 in every 100 (004) and 87 in every 100 (014) were below 70%.
- Expiry: 014's items make up 71 in every 100 units expired in the warehouse (R$ 400 thousand at cost). In other words, the rule blocks a lot and still lets through what expires.
- The rule is not the only cause: the lot already leaves the supplier old.

Why 004 sends an old lot (dry):
- It is not our delay in ordering. When the order is placed, the lot is already 136 days old (median), against 32 for the rest of dry.
- Ordering every 3 or every 30 days gives practically the same age, and this repeats in every quarter (132 to 141 days).
- It is compatible with idle stock at the supplier, but it does not prove intent: it could be large production batches or low sales.
- Today only 8 of 13,621 pallets arrive with 80% or more of shelf life.

Turnover and new minimum (estimates): minimum = minimum sale period + days to sell what arrives + margin. A typical order of 004's A items lasts 7 to 10 days. The result depends on the margin:

| Margin | 004 pallets that would pass |
|---|---|
| 30 days | 99 in every 100 |
| 60 days | 80 in every 100 |
| 90 days | 59 in every 100 |

- Assumptions: turnover from the typical order divided by the ordered sales per day; it does not consider the stock already ahead. The effect on expiry has not yet been simulated.

**Proposal:**
1. Quality and Purchasing define the margin for each group, stricter where there is expiry (chilled).
2. Simulate expiry before changing the rule.
3. Ask the supplier when the lot is produced and how long it sits, and agree on a maximum age at dispatch, in stages.
4. Record who authorizes each exception and review the rule on a set date.

**What the data does not show:** why the lot sits at the supplier, nor how much of the unserved sales is due to the rule and how much to the supplier.

---

## 15. Pilot of the new acceptance rule

**Question:** how far can the acceptance rule be loosened without harming the customer, losses, space and results?

**My first idea:** before changing the rule for everyone, run a pilot with the 10 A-curve items that have the highest possible return and loosen the margin up to the break-even point. The most important limit is the customer: the product must reach them with enough shelf life for them to sell it.

How we tested (10% dataset, 24 months; estimates):
- We redid the 24 months day by day, item by item, with the customers' real orders. The model was calibrated to reproduce each item's real cut.
- For the customer, we measured units delivered with shelf life below the minimum sale period.
- We tested the 70% rule applied strictly, margins from 150 to 0 days, accepting all loads, and a fixed minimum shelf life per product.

**What the data shows:**
- Dry (8 items, all from 004): the break-even is a margin of 18 days. It is set by the item with the shortest shelf life (SKU000447, 180 days): with less than 18 days it starts to expire; with more, the cut rises again. With 18 days:
  - the cut falls from 15–46% to 0–1.5%;
  - no expiry;
  - the customer does not get worse off;
  - about 42 more pallets on average in the dry zone;
  - estimated net gain of R$ 4.45 million (upper bound).
- Chilled (SKU000471, from 014): the rule also recovers sales. With the fixed minimum shelf life, 99 in every 100 loads pass and the cut falls from 31% to under 1%, with no increase in expiry. The other 014 item in the pilot (SKU000506) was left out: the model could not reproduce its real expired quantity.

Four findings that change the design of the rule:
1. The 70% rule applied strictly would bring the warehouse down: the cut would go to 78–93% on these items. Today it is the exceptions, with no record, that keep sales going. The rule is not being followed because it does not work.
2. Rejection spiral: when the rule considers the size of the load that arrives, one rejection raises the next order. The larger order takes more days to sell and is rejected again. On SKU000447, the cut reaches 56% with a 45-day margin and 96% with 60. The rule cannot depend on the order "inflated" by the previous rejection.
3. A proportional margin of 10% of shelf life gives the same result in all dry items. It is simpler to explain and apply than one number of days for everything.
4. An assumption that fell: we tested requiring that the customer receive, besides the minimum sale period, the time between their orders (as "time to sell"). In chilled, this gave a minimum shelf life larger than the product's whole life, and the cut would go from 3% to 49% on the A items. The data does not support this requirement: returns for shelf life are practically equal in all areas (about 0.15% of units sold), and the interval between orders is irregular, that is, it does not measure how long the customer takes to sell. Without that component, the chilled cut stays at 2.6%.

**Proposal: a 2-level rule** (so as not to weigh on daily operations):
1. A items (119, 80% of sales): minimum shelf life on arrival calculated per product, recalculated once a month: minimum sale period + days to sell a normal order + 10% of shelf life (from 36% to 40% of shelf life on the pilot's dry items). It does not look at the day's stock or the load size, so there is no spiral. In the test, a cut of 0–1.8% in dry, with no expiry.
2. B and C items: area rule: minimum sale period + 10% of shelf life, with no item-by-item calculation.
- At the dock, the operator sees one number per item (screen or label). Every exception is recorded with the name of who authorized it, and the rule is reviewed on a set date.
- To protect the customer, follow returns for shelf life every month; if they rise, review the item's minimum.
- Left for later, only if needed: a customer-specific rule at dispatch (shorter lots for those who sell faster).

**What the data does not show:** the real time the customer takes to sell and the cost of using overflow at the peak, when the dry zone already passes 98%.

---

## 16. The acceptance rule across the 119 A-curve items

**Question:** does the per-product minimum shelf life rule, tested in the pilot, work for all A-curve items?

**My first idea:** the result shows an interesting optimization, but one that calls for caution. Before considering the rule consolidated, these items need constant follow-up for at least a quarter.

**What the data shows** (10% dataset, 24 months; estimates; 112 of the 119 items reproduced by the model; A curve by revenue sold, units delivered × price, up to 80% of the cumulative total):

| Area | Items | Product shortage: today → with the rule | Expired (units) | Estimated gain over 24 months |
|---|---|---|---|---|
| Dry | 62 | 8.8% → 3.0% | 4,971 → 0 | R$ 4.99 million |
| Chilled | 30 | 3.0% → 2.6% | 1,279 → 1,424 | R$ 0.15 million |
| Frozen | 20 | 0.5% → 0.6% | 0 → 0 | about zero |

- No item got worse. 11 improved: the 10 dry items of Supplier 004 and one chilled item of 014 (SKU000471).
- Almost all the gain comes from 004 (R$ 4.97 million). For the other suppliers the rule does not change the result.
- The calculated minimum shelf life is around 37% of shelf life in dry and frozen and 44% in chilled; 99 to 100 in every 100 loads pass.
- The customer does not get worse off: units delivered below the minimum sale period stay equal (0.33% in chilled and practically zero in dry).
- Points of attention: chilled expiry rises by 145 units (11%) and the dry zone needs about 47 more pallets on average.
- The rule does not solve the product shortage of 007 (up to 23%) and 009 (up to 21%): there the cause is delivery delay, which has its own plan (entries 8 and 13).
- Seven chilled items were left out, because the model did not reproduce their real expired quantity; among them SKU000506, from 014.

**Proposal: roll out with follow-up of at least a quarter**
- Monthly indicators, per item: product shortage, expired, returns for shelf life, dry zone occupancy and exceptions authorized at the dock.
- Triggers to review the item's minimum: expired or returns for shelf life above today's level for two months in a row.
- Who: Quality/Receiving (rule and exceptions), PCP/Stock (indicators) and Purchasing (suppliers 004 and 014).
- When: monthly review; decision to keep, adjust or roll back at the end of the quarter.

**What the data does not show:** how customers really behave with shorter shelf life and the cost of the extra space at the peaks.

---

## 17. Safety stock tied to the forecast error

**Question:** how much reserve stock does each item need to cover the forecast error and the supplier's delay, and how much does it cost in money and space?

**My first idea:** protection should change by group. For A items, the ideal is not to run short, even if stock is left over; for B and C, I accept some shortage, because too much stock of a C item takes up space that A and B need. The reserve for A covers the forecast error and the supplier's delay; for B and C, only the forecast error. Since space is already a problem, my second idea was to buy smaller quantities more often, to turn stock over faster, as long as the logistics cost pays off. Purchases are generated by the system and freight is paid by us, directly or indirectly (in the product price).

**How I tested:** I redid the year from Nov 2025 to Oct 2026 day by day, with each day's real sales, the real starting stock, and lead times and rejections drawn from each supplier's real purchases in the same month. Only the purchase rule changes; the forecast is the one from the previous problem (regression with a level from the last 180 days, without promotion days, and a 52-week moving average on the CZ items). The reserve is the forecast error over the delivery lead time multiplied by a protection factor: A 99, B 95, C 90 and CZ 85 in every 100 purchases without running short (A 99 is my choice; B, C and CZ are Claude's choices, still to be analyzed). Today's rule, simulated, reproduces the real stock (548 thousand units against 547 thousand) and a shortage of 8.2% (real: 7.6%). Scripts: [src/safety_stock_forecast.py](../src/safety_stock_forecast.py) and [src/safety_stock_simulation.py](../src/safety_stock_simulation.py); result in [reports/phase4/04g_estoque_seguranca_resumo.csv](../reports/phase4/04g_estoque_seguranca_resumo.csv).

**What the data shows** (10% dataset, test year; estimates; 5 repetitions per scenario, a variation of about 0.3 point in shortage):

| Scenario | Product shortage | Average capital in stock | Days above capacity (dry / chilled / frozen) |
|---|---|---|---|
| Current rule (simulated) | 8.2% | R$ 3.58 million | 5 / 0 / 13 |
| Reserve by group | 4.8% | R$ 4.63 million | 69 / 131 / 94 |
| Reserve by group, A at 99.5 | 5.2% | R$ 4.86 million | 78 / 169 / 115 |

- Excluding the suppliers with chronic rejection (004 and 014), shortage falls from 3.1% to 0.4% on A, from 5.0% to 1.8% on B and from 8.3% to 4.1% on C. For the late ones: 007, from 13.8% to 2.1%; 009, from 17.4% to 3.1%.
- For 004 (29% to 24%) and 014 (37% to 25%) shortage stays high: reserve does not solve load rejection.
- Capital rises 29% (about R$ 1.04 million), almost all on the A items (+103 pallets; B +4; C +2). Reducing the C reserve would free almost no space: the A items are what occupy it.
- A 99.5 does not reduce shortage and takes more space: it stays at 99.
- The lead time that goes into the calculation is the supplier's real average lead time. With the agreed lead time, B and C end up worse than today.
- Maximum gain: up to R$ 3.6 million of margin a year (assuming all shortage becomes lost sales). The extra capital costs about R$ 157 thousand a year (15% a year).
- The +2% capital estimate from the first analysis (Phase 4 summary) does not hold: simulating the year, capital rises 29%. The order point is also not "unrelated to lead time": counting the purchases already on the way, the order position follows the item's lead time (correlation 0.82; the 0.09 in the summary looked only at stock on the shelf). What today's rule lacks is the reserve, not the lead time.

**Smaller purchases in chilled (the space bottleneck):**

| Quantity per purchase | Average occupancy | Days above capacity | Purchases per year | Trucks per year | Shortage in chilled |
|---|---|---|---|---|---|
| As today | 95% | 131 | 9,428 | 1,389 | 1.4% |
| 75% | 90% | 75 | 12,035 | 1,415 | 1.5% |
| 50% | 85% | 21 | 17,621 | 1,441 | 1.7% |

- The chilled suppliers already deliver almost every day, with trucks of 4 to 6 pallets at the median (the largest recorded load is 26). Buying less each time barely increases trucks (+2% to +4%); what increases is the number of purchases (+28% to +87%).
- Freight cost (estimate, market value): R$ 8.72 per km driven, national average for August 2026 (Edenred Repom Road Freight Index), without the refrigerated-load surcharge, times 300 km round trip (my assumption, to confirm) = R$ 2,616 per trip.
- Cost of each extra system-generated purchase (estimate): I found no Brazilian reference. I used two points: R$ 0 (fully automatic purchase, only freight counts) and R$ 82 (US$ 14 × R$ 5.87, rate of 18 Nov 2026), the low end of the US$ 14 to over US$ 54 per purchase order range published by APQC. The APQC median of US$ 55 covers the whole process, including physical delivery, and so was discarded.

| Per year (10% dataset) | 75% | 50% |
|---|---|---|
| Extra trucks | 25 | 51 |
| Extra freight | R$ 66 thousand | R$ 134 thousand |
| Extra purchases (R$ 0 / R$ 82 each) | R$ 0 / R$ 214 thousand | R$ 0 / R$ 673 thousand |
| Less money tied up (15% a year) | R$ 11 thousand | R$ 25 thousand |
| Margin lost from slightly higher shortage | R$ 22 thousand | R$ 63 thousand |
| Net cost | R$ 77 thousand to R$ 291 thousand | R$ 172 thousand to R$ 846 thousand |
| Days above capacity avoided | 56 | 110 |
| Cost per day avoided | R$ 1.4 thousand to R$ 5.2 thousand | R$ 1.6 thousand to R$ 7.7 thousand |

Freight barely changes, because the trucks already arrive mostly empty. The cost is in how many more purchases the system and receiving absorb. Reducing the quantity only pays off if a day above capacity in the cold costs more than the last row of the table.

**Where the project stops:** the choice between 100%, 75% and 50% depends on what a day above capacity costs in chilled, and the project does not have that number: there is no cost of overflow, third-party chambers or shelf-life loss for the cold. Also, the simulator measures occupancy but does not cap stock by capacity, so it does not show what happens at receiving, storing and picking when space runs out. Without those two pieces of data, any choice would be a guess. It stays open as a question for the company: what does a day above capacity in chilled really cost?

**Source of the project's only space cost (R$ 344 per pallet position a year, dry), used in entries 8 and 13:** it is a project assumption, not data from the operation or the market. The calculation is in [src/scenario_safety_stock_supplier007.py](../src/scenario_safety_stock_supplier007.py) (line 10): R$ 24 per m² per month × 16,500 m² × 12 months ÷ 13,824 dry pallet positions = R$ 343.75. The 13,824 positions come from the layout ([docs/layout.md](layout.md)). The R$ 24 rent and the 16,500 m² area come from the project configuration (`config/parameters.yaml`), set during construction, and I have not yet reviewed how they were chosen; they are not in [docs/assumptions.md](assumptions.md). As a market reference, the asking rent of high-standard logistics warehouses in Brazil was R$ 30.4 per m² per month in the first half of 2026 (JLL) and R$ 35.10 in the third quarter (Binswanger). With R$ 35.10 the cost would rise to about R$ 503 per position a year (+46%). This value does not enter any calculation in this entry; it is here to explain why there is no equivalent cost for the cold.

**What the data does not show:** the real cost of a system-generated purchase, whether the supplier accepts smaller orders, whether the supplier's freight is charged separately or already in the price, and whether the 300 km are realistic.

*Note of 7 Dec: the forecast used in this entry carried information from the future (ABC/XYZ classes and promotions). Redone without it, capital rises about 32% instead of 29%; shortage and occupancy stay practically the same. See entry 19.*

---

## 18. How much of the expired stock comes from violated FEFO, and what breaking FEFO costs

**Question:** how much of the 81,421 expired units comes from picking out of shelf-life order (FEFO, "first expired, first out") and, going one step back, what breaking FEFO costs in total, not only on one item? The answer says whether the rule can be loosened or must be followed strictly.

**My first idea:** look at the order volume of the item that expired: if the item is fast-moving, it was probably a FEFO failure. And before deciding anything, answer how much breaking FEFO costs, in money and adding everything up, because that is what says whether it can be loosened. For the loosening rule, I chose to look at the remaining shelf life of the old lot: the old lot can be skipped if it still has at least X days of shelf life remaining.

**How I tested:** first I checked what the data calls "expired": the lot is always written off 1 day after it loses the minimum sale period (not after the expiry date), and no picking left a lot below that minimum. The movements close with the stock of each of the 62,611 lots (difference zero). Then I made three measures: (1) the ceiling, counting only units from newer lots picked while the old lot that would later expire was still sellable; (2) the counterfactual, redoing the 24 months lot by lot with the same sales each day, changing only which lot leaves (the real case and the rules use the same engine, and the real case reproduces exactly the 81,421 units and R$ 571,534); (3) the cut demand, to see whether units that expired could have served orders not fulfilled. The tolerance rule X counts the old lot's remaining shelf life minus the product's minimum sale period. Scripts in [src/fefo_expiry/](../src/fefo_expiry/) (00 to 06); results in [reports/phase4/fefo/](../reports/phase4/fefo/).

**What the data shows** (10% dataset, 24 months; estimates; values at product cost):

| Measure | Result |
|---|---|
| Expired in the period | 81,421 units, 234 lots, R$ 571,534 (chilled 65,071 units; dry 16,350; frozen 0) |
| Expired from suppliers 004 and 014 | 64,367 units (79%) |
| Ceiling: units that could have left if the old lot had been picked first | 931 units (1.1%), R$ 6,734 (1.2%), in 7 of the 234 lots |
| Counterfactual with perfect FEFO | 81,421 units and R$ 571,534: nothing changes; 12 lots change, 667 units stop expiring and 667 units start expiring in others |
| Cut demand with a lot that later expired in stock | 0 units (7.4% of the order is cut, 83% of that with no sellable stock at all) |

- With fixed sales, total expired does not depend on the order of exit: it is what came in minus what went out minus the other losses. FEFO would only change expired if the units saved served orders that are cut today, and that does not happen: no cut on the item occurred while a lot that later expired was sellable in stock.
- **My fast-turnover idea is not confirmed.** The third of items with the fastest turnover concentrates 61,690 of the 81,421 expired units, but the FEFO ceiling on it is 0.5% (on slow turnover, 3.5%). The fast items expire because the lot is huge, not because it was picked out of order.
- **Cause of the expired lots** (estimate, criterion per lot): lot larger than the item's sales in the sales window, 107 lots, 68,712 units, R$ 466 thousand (84%); lot that fit but overlapped other lots, 124 lots, 12,117 units, R$ 101 thousand (15%); FEFO violated, 3 lots, 592 units, R$ 4,227 (0.7%). The cause is purchases larger than the possible sales in the window, concentrated in 004 and 014, which arrive with little shelf life (entries 14 to 16).
- The first analysis (Phase 4 summary) showed FEFO violated in 19.3% of SKU-days (15.6% of units). That remains right as a measure of violation, but it almost never turns into expiry.

**What breaking FEFO costs:**

| Cost | Result |
|---|---|
| Expiry caused by the violation | close to zero: ceiling of R$ 6.7 thousand in 24 months, net R$ 0 in the counterfactual |
| Return for short shelf life (EXPIRING_SOON) | 73,088 units, all discarded, R$ 550,719 at cost (R$ 789,411 at price); the rate is flat across all bands of remaining shelf life at dispatch (0.13% to 0.16%) and the median shelf life of the returned lines equals that of the others: in the data, it does not depend on FEFO |
| Complaint or loss of customer for short shelf life | no data |

**What following FEFO strictly costs:** there is no time data, so the cost per occurrence is **my assumption** (R$ 5, 10 and 20, around 10 to 20 minutes of operator time). An occurrence is a day on which the picking of an item had to go to a different lot than the real one. Most of the units already leave from reserve (77%), so the effort is fetching another pallet, not an extra replenishment.

| Rule | Occurrences in 24 months | Cost at R$ 5 / R$ 10 / R$ 20 | Units that change lot | Expired |
|---|---|---|---|---|
| X = 14 days | 310 | R$ 1.6 thousand / 3.1 thousand / 6.2 thousand | chilled 0.4%; dry 0 | same |
| X = 30 days | 1,926 | R$ 9.6 thousand / 19.3 thousand / 38.5 thousand | chilled 2.5%; dry 0.4% | same |
| X = 60 days | 3,903 | R$ 19.5 thousand / 39.0 thousand / 78.1 thousand | chilled 5.6%; dry 1.2% | same |
| Strict FEFO | 47,783 | R$ 239 thousand / 478 thousand / 956 thousand | chilled 5.6%; dry 14.9%; frozen 19.7% | same |

The maximum possible benefit is R$ 6,734. Strict compliance would only pay off if each occurrence cost less than R$ 0.14; with X = 30 days, less than R$ 3.50.

**What this means:** FEFO does not need to be followed strictly to protect against expiry: the order of exit is not what makes the product expire. Expiry calls for attacking the size of the purchase and the shelf life the supplier delivers (entries 14 to 16). Loosening is cheap and safe in this data, but there is no significant impact: expired is equal under all the rules tested. Before giving up FEFO in real operation, we still need to measure what the customer does with product of shorter shelf life.

**What the data does not show:** the real cost of fetching another pallet (time, travel, address), complaints and customer loss for short shelf life, and what happens to the cold-failure losses when the lot that leaves changes (with strict FEFO, 3,411 units of write-offs tied to a specific lot would have no stock in it; I did not evaluate the effect). The cause classification and the demand per item are estimates.

---

## 19. Demand forecast by item

**Question:** which forecasting method makes the smallest error on each item's sales over the supplier lead time, and what is that worth in money?

**My first idea:** use a regression with the sales history and the special dates (Christmas and promotions), instead of just repeating the average of the past. The simpler the method, the better, and it must be tested fairly: each day's forecast may only use what was known up to the day before.

**How I tested:** "walking through time". Each day from Nov 2025 to Oct 2026 is a forecast: I use only what was known up to the eve and compare it with what the item really sold in the following days. The error that matters is the one on the total sold during the supplier lead time (chilled and frozen 4 days, dry 10), summed and weighted by sales (a big item weighs more). Demand = quantity ordered, so the cut is not hidden. Items are split into ABC groups (revenue) and XYZ (variation of daily sales). Methods compared: naive (same weekday last week), moving average of 4 and 52 weeks, exponential smoothing, Croston (intermittent sales) and the regression (weekday, Christmas, post-Christmas and three promotion discount bands; item level from the last 180 days, without promotion days). Promotions in three scenarios: never communicated, as today (only the 43% communicated to planning, 14 days ahead) and communicated one month ahead for all. Script: [src/forecast_backtest.py](../src/forecast_backtest.py); result in [reports/phase4/04f_forecast_summary.csv](../reports/phase4/04f_forecast_summary.csv).

**First version and correction (7 Dec):** the first version of this test (30 Nov) had information from the future: the ABC/XYZ classes came from the test year itself, the item level was chosen among six versions on the same year, and the regression learned from promotions that planning only found out about later. I redid it without that: classes are recomputed every 28 days from the previous 365 days, a promotion only counts if planning already knew about it on that day, and the script chooses nothing on the test year (the versions appear side by side). The error rose by 0 to 1 point; the general conclusion did not change. The numbers below are from the redone version.

**What the data shows** (10% dataset, 599 items, 365 test days; estimates):

| A items (error over the lead time) | As today | One-month notice |
|---|---|---|
| Naive | 22.7% | 22.7% |
| Moving average 52 weeks | 18.6% | 18.6% |
| Regression, 180-day level | 17.8% (bias +0.9%) | 15.0% (bias +1.2%) |

| Group | Classes | Regression (as today / one-month notice) | Moving average 52 wk |
|---|---|---|---|
| A | AX, AY | 17.8% / 15.0% | 18.6% |
| B | BY, BZ | 22.9% / 21.6% | 23.9% |
| C | CY, CZ | 32.6% / 31.8% | 33.3% |

- The regression beats the moving average, but only slightly when promotions are as today: 0.8 point on A items, 1.0 on B and 0.7 on C. With a one-month notice, the gain on A rises to 3.6 points. The strongest argument is the promotion notice, not the regression.
- The less an item sells, the less predictable it is: the error goes from about 18% (A) to 33% (C). For C items, the forecast is not the main lever; they need more reserve (entry 17).
- Croston loses in every group (A 21.4%, C 39.2%): it ignores the weekday, and that effect weighs more than the irregularity of sales.
- In group CZ the regression and the moving average tie (37.1% against 38.0%); by the "the simpler the better" rule, a 52-week moving average will do (Claude's choice).
- Choosing the item level is a trade-off, not a win: with the all-history level, the error on A is lower (16.6%), but the forecast comes out low (bias −2.6%, risk of shortage); with 180 days the bias is close to zero (+0.9%). I kept 180 days as a stated decision, made after seeing the 30 Nov test.
- Classes change: 49 of the 599 items end the year in another group (178 changes in 14 refreshes). The group sizes at the start of the test are AX 10, AY 112, BY 116, BZ 48, CY 44 and CZ 270.
- The 1-day error is much larger (30% on A, 80% on C): the forecast serves the lead time, not the day.

**Correction of entry 17 (safety stock):** entry 17 was built on the first version's forecast. I reran it with the forecast without information from the future (and with each item protected by the group it was in on that day). The result confirms the entry, with one number that changes: capital in stock rises about **32%** (R$ 4.73 million), not 29% (R$ 4.63 million). Shortage with the reserve by group stays at about 4.8% to 5.0%, within the simulation noise (about 0.3 point with 5 repetitions; with 20 repetitions, 4.93% before and 4.77% after). Chilled occupancy stays at 95% (131 to 135 days above capacity) and dry rises from 80.7% to 82.7%. A at 99.5 still does not pay: R$ 245 thousand more capital for 0.15 to 0.2 point less shortage. The entry 17 scripts were updated and the results are in [reports/phase4/04g_estoque_seguranca_resumo.csv](../reports/phase4/04g_estoque_seguranca_resumo.csv).

**What the data does not show:** whether a one-month notice is possible (today only 43% of promotions reach planning); whether today's planning uses any forecast (I did not find the forecast the company used in the database); and the effect of the forecast on expiry.

**Limits:** demand = quantity ordered; item price held constant for the ABC revenue; 16 items left the catalog before the test and still get a forecast (they add 0.1 to 0.5 point of error); the choice of 180 days was made after seeing the 30 Nov test; 10% scale.

**Next steps (5W2H):**

| Item | Plan |
|---|---|
| What | Ask sales to give planning the promotions one month ahead |
| Why | Cuts the A-item error by 2.8 points (17.8% to 15.0%) and leaves the bias close to zero |
| Where | Sales and planning (PCP) |
| When | To be defined (suggestion: before the next big campaign) |
| Who | Sales (notifies) and PCP (uses it in the forecast) |
| How | List of promotions with item, dates and discount, sent to planning |
| How much | No investment; only the process (estimate) |

In addition: track the forecast error and bias by group every month, and review the method if bias stays above 5% for two months in a row.

---

## 20. Stock of discontinued items: why all expired dry stock comes from them

**Question:** what happens to an item's stock when it leaves the catalog, how much does it cost, and how can it be avoided? The first analysis (Phase 4 finding 5) said that 18 discontinued dry items held about R$ 100 thousand and 50 pallets, that took about 18 months to clear, and proposed active liquidation.

**My first idea (processes and production planning):** warn customers three months ahead. Discontinuation is decided by the product's turnover and return, so probably by sales: the commercial team tells operations, which plans the discontinuation, and operations tells purchasing.

**How I tested:** I counted each item's stock only **after** its discontinuation date, the write-offs after that date and what arrived after it; I looked at weekly sales in three windows before the date; and I simulated two sets of scenarios: (1) cancelling open purchase orders and/or selling on for N days at the pace of the previous 91 days; (2) stopping purchases on the day of the notice (30, 60 or 90 days ahead), with real sales up to the date. Script: [src/discontinued_stock.py](../src/discontinued_stock.py); results in [reports/phase4/descontinuados/](../reports/phase4/descontinuados/).

**What the data shows** (10% dataset, 24 months; estimates; values at product cost):

- **Nothing cleared through sales.** Orders for the 18 items stop the day before the discontinuation date; after it there is no order at all. The stock left through **expiry write-offs**: 16,436 units, R$ 120 thousand, in 17 items. Two items (SKU000136 and SKU000340) still held 1,038 units at the end of the data.
- **All expired dry stock comes from here:** R$ 120,301 of the R$ 120,312 expired in the dry zone (100%) and 21% of all expired stock in the DC (the rest is chilled, entry 18).
- **The first analysis's R$ 100 thousand measured something else:** it was a snapshot from Nov 2024, when several of these items were still active and selling. Counting only what remained after the date, the peak is R$ 105 thousand and 39 pallets (Jul 2025).
- **More than half arrived after the decision:** 9,402 accepted units (R$ 55 thousand), in 13 items, were received after the date, a median of 5 days later. They were orders placed before and never cancelled. "No purchases after discontinuation" is true, but hides this.
- **Stock on the decision day was small:** it covered a median of 8 days of normal sales (pace of the previous 91 days).
- **Lots arrived in good shape and sat still:** median of 87% shelf life at receiving; the write-off happens on average 240 days after discontinuation. There were about 8 months to return, transfer or liquidate.
- **Space:** the idle pallets take on average 1.5% of the dry positions. On the 137 days the dry zone overflowed there were on average 20 idle pallets against 76 overflow pallets; on 22 of those days, removing them would have avoided the overflow.
- **Sales were not falling before the date:** of the 7 items with 26 weeks of history, 3 were falling; the median of the last 4 weeks over the start is 1.06. In real life, an item discontinued for low turnover was already selling less. This is a limit of the simulation.

| Scenario (estimate) | Remaining loss | Versus today |
|---|---|---|
| Today | R$ 127 thousand | 100% |
| Only cancel open purchase orders | R$ 72 thousand | 57% |
| Sell on for 14 days, no cancelling | R$ 51 thousand | 40% |
| Cancel and sell on for 14 days | R$ 24 thousand | 19% |
| Cancel and sell on for 30 days | R$ 21 thousand | 16% |

What remains is a single item, SKU000159, which had had no sales for 90 days when it was discontinued: for it, liquidation or return is still needed. Selling on assumes sales continue at the pace of the last 3 months; since in the data they stop on the date, this is a ceiling, not a forecast. Cancelling the orders does not depend on that assumption, but assumes all of them could be cancelled (some could already be on the road).

**Test of my idea (three months' notice):**

| Stop buying on the notice day | Items testable | Idle leftover | Customer orders not served until the date |
|---|---|---|---|
| 30 days ahead | 17 | R$ 139 | 47% |
| 60 days ahead | 15 | zero | 73% |
| 90 days ahead | 13 | zero | 79% |

- The notice solves the idle stock, but if purchasing simply stops buying when it gets it, the item runs out within weeks and the customer goes without: it trades loss for shortage. The notice has to mean "buy only what is needed to reach zero on the end date"; with a 4 to 10 day lead time, purchasing really stops only in the last 1 to 2 weeks. The three months are for the customer to plan.
- The chain commercial → operations → purchasing has two hand-offs, and each is a point where the notice gets delayed; that is what happened in the data (orders not cancelled). Better a single notice, at the same time, to operations, planning and purchasing.
- Warned ahead, the customer may switch products earlier and buy less, and the leftover grows. The simulated data does not show this; that is why the purchase plan for the period must be reviewed every week.

**What this means:** the idle stock of discontinued items is a process failure, not overbuying: the decision does not reach purchasing in time and nobody owns the leftover. It is a small loss next to the cold chain (about R$ 8.4 million), but it is the only cause of expired dry stock and the fix is cheap.

**Next steps (5W2H):**

| Item | Plan |
|---|---|
| What | Discontinuation routine: 90-day notice, purchase plan to reach zero, cancelling the orders above the plan, and a destination for the leftover within 30 days |
| Why | All expired dry stock (R$ 120 thousand in 24 months, 10% scale) comes from discontinued items; cancelling and selling on cuts the loss by about 80% (estimate) |
| Where | Commercial, planning, purchasing and dry-zone operations |
| When | At the next discontinuation |
| Who | Commercial decides, notifies customers, operations, planning and purchasing at the same time, and owns the leftover; planning makes the plan and reviews it weekly; purchasing cancels the orders |
| How | A single notice with a task list and an owner for each task; monthly indicator of value held in discontinued items |
| How much | No investment; only the process |

**What the data does not show:** how sales fall in real life before and after the notice; whether open orders can be cancelled (cost and deadline with the supplier); how much is recovered in liquidation or return; and who decides discontinuation in this company (the chain above is my proposal).

---

## 21. Why cold pallets sit on the dock (finding 9 and dock time)

**Question:** why do so many chilled and frozen pallets go over the maximum dock time, what does it cost and what can be done? The first analysis recorded two separate things: 71% of pallets arrive between 7h and 12h (finding 9, with the proposal to spread the schedule "at no cost") and, apart from it, that 26% of chilled and 61% of frozen pallets go over the limit of [POP-01](sops/POP-01_recebimento_refrigerado.md) (30 min chilled and 15 min frozen, from unloading to putaway).

**My first idea:** give chilled and frozen priority at the dock, since they are the most sensitive. The morning bunching may come (a possibility, not a certainty) from poor replenishment planning. A warehouse does not receive only until 11h: there must be an afternoon team, and a third team in A, B and C shifts, from 6h to early evening, could be better than daily overtime. After seeing the cause: the bottleneck is putaway, not unloading; unloading has to follow the putaway pace (if putaway takes 5 min per pallet, unloading takes at least that; for frozen, 7 min), with priority for frozen, and trucks spread over the day.

**How I tested:** I split each pallet's time into truck wait, unloading and putaway; ordered each truck's pallets by unloading time; linked each lot's cold-chain loss to its dock time, to the truck temperature and, to remove the "bad day" effect, compared lots from the same truck. Finally I simulated unloading at the putaway pace: each pallet waits like the first in line today, the loss comes from the rate of each time band, and the queue at the door is computed with one door per cold zone, with the real arrivals and with trucks spread from 6h to 17h. Script: [src/dock_time.py](../src/dock_time.py); results in [reports/phase4/doca/](../reports/phase4/doca/).

**What the data shows** (10% dataset, 24 months; estimates; values at product cost):

- **The bunching comes from the schedule, not from replenishment.** Purchase orders are placed evenly from Monday to Saturday and trucks arrive evenly across the week; the bunching is within the day and the same for almost every supplier. 78% of the booked slots are between 7h and 11h59, and 71% of pallets arrive in that window. My replenishment-planning idea is not confirmed.
- **There is an afternoon team, but little load for it:** shift 1 (about 6h to 14h) stores 79% of the pallets, and shift 2 (14h to 21h), 21%. There are 4 putaway operators, serving all three zones.
- **Why pallets sit:** the truck is unloaded in one go, one pallet every 4 min, but putaway takes 5 min per pallet for chilled and 7 min for frozen. The queue grows with each pallet unloaded:

| Pallet position in the truck | Chilled: dock time | over 30 min | Frozen: dock time | over 15 min |
|---|---|---|---|---|
| 1st to 3rd | 7 min | 9% | 9 min | 14% |
| 4th to 6th | 12 min | 13% | 18 min | 69% |
| 7th to 10th | 18 min | 17% | 29 min | 100% |
| 11th to 15th | 26 min | 22% | 40 min | 100% |
| 16th onward | 36 min | 88% | 60 min | 100% |

  For frozen, the way the process works, the 15-min limit is only possible for the first pallets of each load. The 4 operators have exactly the same times: it is the method, not the person.
- **Loss rises with dock time:** from about 0.2% to 0.4% up to 10 min to 21% (chilled) and 35% (frozen) above 60 min. Of the R$ 8.4 million lost in the cold chain, 94% comes from lots over the limit. Outside the January failure, a lot over the limit loses 4.7% chilled and 11.4% frozen, against 0.2% and 0.4% within it.
- **Truck temperature barely matters:** frozen product that arrived between −18 and −15 °C lost 8.4%; below −18 °C, 8.8%. The problem is at the dock, not on the road.
- **It is not a "bad day" effect:** in the same truck (same day, supplier, temperature and team), the lot that stayed 10 min longer than average lost 20.5% for frozen, against 5.5% for the one that left 10 min earlier; for chilled, 6.6% against 2.3%.
- **My priority idea only makes sense with a shared team:** since the same 4 operators store dry, chilled and frozen, priority for frozen takes people from the other zones. I did not measure how much.

**Test of unloading at the putaway pace** (estimate; the loss comes from each time band's rate in the data):

| | Chilled today | Chilled paced | Frozen today | Frozen paced |
|---|---|---|---|---|
| Lots over the limit | 26% | 6% | 58% | 12% |
| Cold-chain loss (24 months) | R$ 3.1 million | R$ 1.2 million | R$ 5.3 million | R$ 1.1 million |
| Truck time at the door (median) | 32 min | 45 min | 23 min | 42 min |
| Truck wait outside, worst 10% | 41 min | 81 min | 3 min | 33 min |
| Same wait with trucks spread 6h–17h | | 0 min | | 0 min |

- Total cold-chain loss would fall from about R$ 8.4 million to about R$ 2.2 million (−74%). It is a **ceiling**: it holds if the relation between dock time and loss in the data holds in the real operation.
- The cost is the truck staying longer at the door. Since each cold zone has a single door and trucks arrive together in the morning, pacing alone makes the outside queue worse; spreading the trucks alone does not take the pallet off the floor. The two ideas complement each other. Waiting outside is less serious than on the dock, because the product stays in the refrigerated trailer; the cost is driver and fleet time.
- A fixed time per pallet does not work well: 5 and 7 min are medians, and putaway takes longer when the room is full or the location is far. The practical rule is a "pull" one: the checker only takes the next pallet off the truck when the putaway operator is back at the door (like a kanban).
- The January failure (26% of the loss) has another cause (entry 10) and is not solved this way.

**What this means:** dock time is not a lack of discipline in the team, it is the design of the process: unloading faster than one can put away. POP-01 must change at the unloading step, and the truck schedule must be spread so the door can absorb the longer time per truck.

**Next steps (5W2H):**

| Item | Plan |
|---|---|
| What | Pilot of unloading at the putaway pace at the frozen door: one pallet at a time, only when putaway is free; the rest waits in the trailer with the cooling on |
| Why | 94% of the cold-chain loss comes from lots over the limit; the scenario points to up to −74% (ceiling) |
| Where | Frozen door first; then chilled |
| When | 4 weeks, compared with the previous 4 |
| Who | Cold-dock checker and receiving lead (execution); Quality (measures loss); scheduling (spreads slots with suppliers) |
| How | Revise the unloading step of POP-01; measure per pallet the dock time, the loss and the truck wait outside; assess A, B and C shifts for putaway |
| How much | No investment for the pilot; the cost is driver waiting and, if putaway is short of people, labor (not computed) |

**What the data does not show:** whether the loss was generated by the simulation from the dock time (I did not open the simulator); whether suppliers accept afternoon slots and waiting longer at the door; the cost of a waiting area inside the cold room or of more putaway staff; and how much dry loses if putaway gives priority to cold.
