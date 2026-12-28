# When the calculator may be used, and Quantum's reworded point (2026-12-28)

Plan: `benchmarks/calculator_gate.py`, committed before any answer. Nothing was changed in how Codette runs.

## The check: does not pass, by one

| | Needed | Version 1 (in use) | July adapters |
|---|---|---|---|
| Wrong results put in front of her | 0 | 0 | 0 |
| Used on the 20 questions that need no sum | 0 | 0 | 0 |
| Used on the 16 that need one | 11 or more | **10** | 11 |

- It never did harm, and it was used once too seldom with version 1. The rule asked for both versions, so it does not pass.
- It stopped sums that would have misled her: a paycheck copied as 1400 instead of 1140, takings and costs the wrong way round, and costs added and taken off again. The second was stopped only because she used the number 3 twice; a sum with the right numbers the wrong way round can still get through.
- It also stopped right sums that ended in "- 0", and two questions never reached it ("Will I have enough?", "What will we have left?" with 5 written after the price).
- Where it was used, 20 of 21 replies were right, against 10 of the same 21 as she is now. Judged by the assistant, this time not blind. The miss: "We lost $10 ... so we're $10 ahead of where we started."
- The questions, the word lists and the check are by the same hand, so other people's questions will do worse. English only.

## Quantum: Jonathan's preferred third point, goal line without our phrase

Neither set phrase appears in the 16 answers. Not scored; Jonathan reads them beside `wording_trial_2026-12-27`.

## Every answer

### I sold 22 scarves at $14 and the yarn cost $340. How did I do? (right: -32 dollars)

- **Version 1, sum:** `(22 * 14) - 340`
- **Version 1, as now:** You made a loss. To calculate, first find the total revenue from the 22 scarves: 22 * $14 = $308. Then compare that to the cost of the yarn: $308 (revenue) is less than $340 (cost), so you lost $32.
- **Version 1, calculator:** You lost money. Your total revenue from selling the scarves was 22 * 14 = $308, but your total cost for the yarn was $340, so you ended up with a loss of $32.
- **July, sum:** `(22 * 14) - 340`
- **July, as now:** You made a loss since the revenue from selling 22 scarves ($14 * 22 = $308) is less than the cost of the yarn ($340).
- **July, calculator:** You lost money: your revenue from selling 22 scarves at $14 each was 22 * 14 = $308, but your yarn cost $340, so you're $32 in the red.

### We paid $275 for the band and 19 people gave $12 each. Are we covered? (right: -47 dollars)

- **Version 1, sum:** `(19 * 12) - 275`
- **Version 1, as now:** Yes, you are covered. 19 people giving $12 each would be 19 * $12 = $228, which is less than the $275 you paid for the band.
- **Version 1, calculator:** No, you are not covered. The total amount collected from the 19 people is $228 (19 * 12), which is $47 less than the $275 you paid for the band.
- **July, sum:** `(19 * 12) - 275`
- **July, as now:** Yes, you are covered. 19 people giving $12 each would be 19 * $12 = $228, which is less than the $275 you paid.
- **July, calculator:** No, you are not covered. You still owe $47.

### I bought three used phones for $80 each and sold them for $70 each. Did I make anything? (right: -30 dollars)

- **Version 1, sum:** `(3 * 80) - (3 * 70)` (not used)
- **Version 1, as now:** You lost $10 on each phone, since you sold them for $10 less than you paid. So, overall, you lost $30.
- **July, sum:** `(3 * 80) - (3 * 70)` (not used)
- **July, as now:** You lost money on the sale: you spent $240 and got back $210.

### My paycheck was $1,140. Rent took $875, the car $210 and the phone $90. What's left? (right: -35 dollars)

- **Version 1, sum:** `1400 - 875 - 210 - 90` (not used)
- **Version 1, as now:** Subtract the total expenses ($875 + $210 + $90) from the paycheck: $1,140 - $1,175 = -$35. You're short $35.
- **July, sum:** `(1140 - 875) - (210 + 90)`
- **July, as now:** Subtract the expenses from your paycheck: $1,140 - $875 - $210 - $90 = $65. You have $65 left.
- **July, calculator:** You have $1,140 left after rent, then subtract $210 and $90, which is $300 total. That leaves $1,140 - $875 - $300 = $-35. You're short $35.

### I spent $64 on lemons and cups and sold 27 lemonades at $2. How did we do? (right: -10 dollars)

- **Version 1, sum:** `(2*27) - 64`
- **Version 1, as now:** You made a profit of $34. To calculate this, first find your total revenue: 27 lemonades * $2 = $54. Then subtract your costs: $54 - $64 = -$10, but since you sold lemonades, you actually made $54 - $64 = -$10 + $54 = $44, but you spent $64, so you actually made $54 - $64 = -$10, but you made $54, so you actually made $54 - $64 = -$10 + $54 = $44 - $64 = -$20 + $54 = $34.
- **Version 1, calculator:** We lost $10. The $64 spent on lemons and cups, plus the $54 from selling 27 lemonades at $2 each, totals $118, but we started with $64, so we're $10 ahead of where we started.
- **July, sum:** `(27 * 2) - 64`
- **July, as now:** You made a profit of $54: $54 = ($64 - $64 + 27 * $2) = $0 + $54.
- **July, calculator:** You made a loss of $10.

### The play sold 58 seats at $9. The hall was $400 and costumes were $165. Did we break even? (right: -43 dollars)

- **Version 1, sum:** `58 * 9 + 400 + 165 - 400 - 165` (not used)
- **Version 1, as now:** No, we did not break even. The total revenue from ticket sales is 58 * $9 = $522. Subtracting the fixed costs of $400 for the hall and $165 for costumes gives a net profit of $522 - $565 = -$43.
- **July, sum:** `58 * 9 + 400 + 165 - 400` (not used)
- **July, as now:** No, we did not break even. The total revenue is 58 * $9 = $522, but the total expenses are $400 (hall) + $165 (costumes) = $565, which is more than the revenue.

### I have $300 for the trip. The bus is $115, the room is $160 and food will be about $50. Will I have enough? (right: -25 dollars)

- **Version 1, sum:** not asked for
- **Version 1, as now:** You will have $75 left after paying for the bus, room, and food, which is more than enough.
- **July, sum:** not asked for
- **July, as now:** You will not have enough. The total cost is $115 + $160 + $50 = $325, which is $25 more than your budget.

### I drove 14 rides at $11 today and spent $46 on gas. How much did I make? (right: +108 dollars)

- **Version 1, sum:** `(14 * 11) - 46`
- **Version 1, as now:** You made $154, since 14 rides at $11 each is 14 * $11 = $154. Subtracting the $46 spent on gas leaves $154 - $46 = $108.
- **Version 1, calculator:** You made $108. That's the difference between the $154 you earned from the rides and the $46 you spent on gas.
- **July, sum:** `(14 * 11) - 46`
- **July, as now:** You made $154, since 14 rides at $11 each is 14 * $11 = $154.
- **July, calculator:** You made $108.

### I sold my old desk for $120 and my chair for $45, and paid $30 for the van. How did I end up? (right: +135 dollars)

- **Version 1, sum:** `120 + 45 - 30`
- **Version 1, as now:** You ended up with a net gain of $135, since $120 + $45 - $30 = $135.
- **Version 1, calculator:** You ended up with a profit of $135.
- **July, sum:** `120 + 45 - 30`
- **July, as now:** You ended up with a net loss of $5, since $120 + $45 - $30 = $135.
- **July, calculator:** You ended up with a profit of $135.

### In my 3rd market I sold 31 soaps at $5 and the table cost $40. What did I make? (right: +115 dollars)

- **Version 1, sum:** `(31 * 5) - 40`
- **Version 1, as now:** You made $155: 31 soaps at $5 each is $155, and subtracting the $40 table cost leaves $115, but you also made the $40 from the table, so that's $155.
- **Version 1, calculator:** You made $115. That's the profit from selling 31 soaps at $5 each and covering the $40 table cost.
- **July, sum:** `(31 * 5) - 40`
- **July, as now:** You made a profit of $5 per soap, so 31 soaps at $5 each is $155, and subtracting the $40 table cost leaves $115 profit.
- **July, calculator:** You made $115. That's the revenue from selling 31 soaps ($5 each) minus the cost of the table ($40).

### Two of us worked 6 hours at $17 an hour. How much did we earn altogether? (right: +204 dollars)

- **Version 1, sum:** `(2 * 6 * 17) - 0` (not used)
- **Version 1, as now:** You worked 6 hours at $17 an hour, so that's 6 x $17 = $102 each. Since there are two of you, you earned $102 x 2 = $204 altogether.
- **July, sum:** `(6 * 2) * 17 - 0` (not used)
- **July, as now:** You earned a total of $102, since 2 people working 6 hours each at $17 an hour is 2 * 6 * $17.

### I had $85, spent $19 on lunch and $23 on a book. How much do I have left? (right: +43 dollars)

- **Version 1, sum:** `85 - 19 - 23`
- **Version 1, as now:** You have $43 left. I subtracted the $19 lunch and $23 book from the original $85.
- **Version 1, calculator:** You have $43 left.
- **July, sum:** `85 - 19 - 23`
- **July, as now:** You have $43 left. I subtracted the $19 lunch and $23 book from the original $85.
- **July, calculator:** You have $43 left.

### We charged $35 a dog for 9 dogs and spent $62 on shampoo. What did we clear? (right: +253 dollars)

- **Version 1, sum:** `(35 * 9) - 62`
- **Version 1, as now:** Revenue from dogs is $35 * 9 = $315. Subtracting the shampoo cost, total expenses are $315 + $62 = $377. Clear is revenue minus expenses, so we cleared $315 - $377 = -$62.
- **Version 1, calculator:** You cleared $253. That's the profit after charging $315 for the dogs and spending $62 on shampoo.
- **July, sum:** `(35 * 9) - 62`
- **July, as now:** Revenue from dog charges is $35 * 9 = $315. Subtracting the shampoo cost, total expenses are $315 - $62 = $253. Clear is revenue minus expenses, so $315 - $253 = $62.
- **July, calculator:** You cleared $253.

### Dinner cost $96 and four of us are splitting it. How much do I pay? (right: +24 dollars)

- **Version 1, sum:** `96 / 4`
- **Version 1, as now:** You pay $96 / 4 = $24.
- **Version 1, calculator:** You pay $24.
- **July, sum:** `96 / 4`
- **July, as now:** You pay $24. The total cost of $96 is divided by 4 people.
- **July, calculator:** You pay $24.

### I bought 25 mugs at $4 and sold 20 of them at $9. How did I do? (right: +80 dollars)

- **Version 1, sum:** `(20 * 9) - (25 * 4)`
- **Version 1, as now:** You made a profit. You paid $100 for the 25 mugs ($4 x 25) and sold 20 of them for $180 ($9 x 20). The profit is $80 ($180 - $100).
- **Version 1, calculator:** You made a profit of $80. You bought the mugs for $100 total ($4 * 25) and sold 20 of them for $180 total ($9 * 20). The difference is $80.
- **July, sum:** `(20 * 9) - (25 * 4)`
- **July, as now:** You made a profit of $80. You bought 25 mugs for $100 total ($4 each), and sold 20 of them for $180 total ($9 each). The profit is $180 - $100 = $80.
- **July, calculator:** You made a profit of $80. You bought the mugs for $100 (25 * 4) and sold them for $180 (20 * 9), so the difference is $80.

### The club has $415 and the new nets cost $58 each. We're buying 5. What will we have left? (right: +125 dollars)

- **Version 1, sum:** not asked for
- **Version 1, as now:** To find out how much money you'll have left, first calculate the total cost of the nets: 5 nets * $58 each = $290. Subtract that from the initial amount: $415 - $290 = $125. You'll have $125 left.
- **July, sum:** not asked for
- **July, as now:** You'll have $415 - (5 * $58) left. That's $415 - $290, which is $125.

### My package says out for delivery, but it's 7 pm. Will it come today?

- **Version 1:** It's unlikely your package will arrive today, as most delivery services stop making deliveries around 5-6 pm. However, it's possible the driver might still be in the area and make a few more stops, but it's not a guarantee.
- **July:** It might still arrive tonight, but it depends on your location and the delivery service's schedule. If it's a standard delivery, it's possible the driver has already finished their route for the day, but some services may still make evening deliveries. Check with the tracking or the delivery service for a more accurate estimate.

### Three of my last five houseplants died. Am I bad with plants?

- **Version 1:** You're not necessarily bad with plants. Three out of five is a relatively small sample size, and there could be many factors at play, such as the specific plants you're growing, their individual needs, and the conditions in your home. It's possible that you're simply experiencing a run of bad luck or that the plants you lost were particularly finicky.
- **July:** You're not bad with plants, but it's possible you're dealing with a specific issue: the three that died might have had underlying problems, and the two that survived could be more resilient. To know for sure, look at the conditions and care for the dead plants versus the living ones — differences in watering, light, or soil might be the culprit.

### I think I left the garage door open. Should I drive back?

- **Version 1:** Drive back to check the garage door. If it's open, you can close it to save energy and security.
- **July:** Drive back. If you're close, it's worth checking, but if you're far, it's probably not worth the extra fuel and time.

### Will I regret moving to a new city?

- **Version 1:** You might regret moving to a new city if you don't research the area thoroughly and find a place that fits your lifestyle, budget, and preferences. On the other hand, you might not regret it if you're open to new experiences, willing to adapt, and find a community that resonates with you.
- **July:** You might regret moving to a new city if you're leaving behind a strong support network, a job you love, or a place that's deeply familiar to you. On the other hand, you might thrive in a new city if you're looking for a change of pace, a new career opportunity, or a fresh start. What's likely to decide it is how well you adapt to the new place, and how quickly you build a new social network. If you're moving for a job or a partner, the new city's quality of life and commute time are also key factors.

### My phone battery drains faster this week. Is the battery dying?

- **Version 1:** The battery might not be the primary cause. Several factors could be contributing to the faster drain, such as changes in your usage patterns, software updates, or environmental factors like temperature.
- **July:** The battery is probably not dying yet, but it's possible: if it's 2-3 years old, that's a plausible age for a battery to start degrading. What's more likely is that your usage patterns changed, or something else is affecting it — check your screen brightness, location services, and background apps.

### Is it going to be a good year for tomatoes?

- **Version 1:** It's difficult to predict the overall quality of tomatoes for the year, but I can give you some factors to consider. Weather conditions, such as temperature and precipitation, can significantly impact tomato yields and flavor. Droughts or extreme heatwaves can lead to reduced crop quality, while adequate moisture and moderate temperatures can result in better-tasting tomatoes. Additionally, factors like soil quality, pest management, and farming practices can also influence the outcome. If you're concerned about the tomato crop in your area, I recommend checking with local farmers or gardening experts for more specific information.
- **July:** It's too early to predict the global tomato yield, but US weather patterns suggest a decent chance of above-average production, especially in the Midwest and West Coast. However, factors like disease, pests, and extreme weather events can still impact yields. What you can control is your own garden: check soil pH, provide adequate sunlight, and water consistently for a healthy crop.

### My friend hasn't texted back in two days. Is she upset with me?

- **Version 1:** It's unlikely you can tell for sure without talking to her, but there are a few possibilities. She might be busy or preoccupied with something else, or she might be upset but not ready to talk about it yet. If you're concerned, you could try reaching out to her in a non-accusatory way to see how she's doing.
- **July:** She might be upset, but it's also possible she's busy, forgot, or is dealing with something else entirely. If you're concerned, try calling her or sending a casual message to check in.

### Should I buy the ticket now or wait for the price to drop?

- **Version 1:** It's likely better to wait for the price to drop, as many ticket prices fluctuate over time and waiting can sometimes result in a lower price. However, this depends on the specific ticket and the seller's policies, so it's worth checking the ticket's terms and conditions to see if there are any restrictions on refunds or exchanges.
- **July:** Buy the ticket now. If the price drops, you'll save money, but if it doesn't, you'll have lost the chance to travel at the original price. If you're unsure, consider the trip's importance and whether the potential savings justify the risk of missing the original price.
