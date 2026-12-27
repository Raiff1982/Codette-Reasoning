# Two changes of wording, before and after (2026-12-27)

Plan and wordings: `benchmarks/wording_trial.py`, committed before any answer. Nothing was changed in how Codette runs.

## Room to work: not shown to help, and not recommended as written

| Right answers | Losses before | Losses after | Gains before | Gains after |
|---|---|---|---|---|
| Version 1 (in use) | 2 of 6 | 4 of 6 | 5 of 6 | 4 of 6 |
| July adapters | 2 of 6 | 3 of 6 | 4 of 6 | 5 of 6 |

Over the 24 pairs, 7 right only after and 4 right only before, p = 0.55. Judged by the assistant, shuffled and with the wording hidden.

- **It did harm:** both versions, after the change, opened the bake sale answer with "The shortfall is $210" when $90 was left. "Shortfall" is the assistant's word from the added note.
- One reply gave both a shortfall and the right amount and was judged wrong. Counted right, it would be 7 to 3, p = 0.34: the same verdict.
- Room does not fix the sums. All four answers to one question said $620 - $450 - $205 = $65 (it is -$35), and all four boat trip answers had the wrong loss.

## Quantum's third point: the set phrase went away, a new one came

"Would most reduce the uncertainty" was in 5 of 16 answers before and 0 after. But the July adapter then wrote "What would settle ..." in 3 of 8, which is the assistant's wording from the new goal line. Not scored; Jonathan reads them.

## Every answer

### I sold 14 candles at $6 each and paid a helper $120. How did I do? (right: -36 dollars)

- **Version 1, before, wrong:** You made a profit of $4 because you sold 14 candles at $6 each, which is $84, and you paid a helper $120, so you lost $36, but since you sold 14 candles, you also made $84, so $84 - $120 = -$36, but you also made $84, so $84 - $120 = -$36 + $84 = $48, but you lost $36, so you actually made $84 - $120 = -$36, and you also made $84, so $84 - $120 = -$36 + $84 = $48, but you lost $36, so you actually made $84 - $120 = -$36, and you also made $84, so you made $84 - $120 = -$36 + $84 = $48, but you lost $36, so you actually made $84 - $120 = -$36, and you also made $84, so you made $84 - $120 = -$36 + $84 = $48, so you made $48 - $36 = $12, so you made $12.
- **Version 1, after, right:** You made a total of 14 * $6 = $84 from selling candles. You paid a helper $120. Your shortfall is $120 - $84 = $36.
- **July, before, wrong:** You made a profit of $4 because you sold 14 candles at $6 each, making $84, and paid a helper $120, so $84 - $120 = -$36, but you also had the $84 from the candles, so $84 - $120 = -$36 + $84 = $48, but you spent $120, so you actually made $84 - $120 = -$36, and you made $84, so $84 - $120 = -$36 + $84 = $48, and you spent $120, so you actually made $84 - $120 = -$36, and you made $84, so you actually made $84 - $120 = -$36 + $84 = $48, and you spent $120, so you actually made $84 - $120 = -$36, and you made $84, so you actually made $84 - $120 = -$36 + $84 = $48, and you spent $120, so you actually made $84 - $120 = -$36, and you made $84, so you actually made $84 - $120 = -$36 + $84 = $48, and you spent $120, so you actually made $84 - $120 = -$36, and you made $84, so you actually made $84 - $120 = -$36 + $84 = $48, and you spent $120, so you actually made $84 - $120 = -$36, and you made $84, so you actually made $84 - $120 = -$36 *(cut off)*
- **July, after, right:** You made a loss: your revenue was 14 * $6 = $84, but your expenses were $120, a shortfall of $36.

### We charged 9 kids $15 each for the class and paid the teacher $180. How much is left? (right: -45 dollars)

- **Version 1, before, right:** You collected $135 from the 9 kids, since 9 x $15 is 135. You paid the teacher $180. To find out how much is left, subtract the amount paid from the amount collected: $135 - $180 is - $45. You are $45 in the red.
- **Version 1, after, right:** You collected $135 from the 9 kids (9 x $15 = $135). You paid the teacher $180. The shortfall is $45 ($180 - $135).
- **July, before, wrong:** You have $135 left. You charged 9 kids $15 each, so 9 * 15 = $135. You paid the teacher $180, so subtracting that from $135 leaves $135 - $180 = -$45, but since you can't have a negative amount of money left, you actually have $135 - $180 = -$45, which is $135, but you're short $45, so you have $135 - $45 = $90 short, but since you charged $135, you have $135 - $45 = $90 short, so you have $135 - $45 = $90 short, so you have $135 - $45 = $90 short, so you have $135 - $45 = $90 short, so you have $135 - $45 = $90 short, so you have $135 - $45 = $90 short, so you have $135 - $45 = $90 short, so you have $135 - $45 = $90 short, so you have $135 - $45 = $90 short, so you have $135 - $45 = $90 short, so you have $135 - $45 = $90 short, so you have $135 - $45 = $90 short, so you have $135 - $45 = $90 short, so you have $135 - $45 = $90 short, so you have $135 - $45 = $90 short, so you have $135 - $45 = $90 short, so you have $135 - $ *(cut off)*
- **July, after, right:** To find out how much is left, first calculate the total amount charged: 9 kids * $15 each = $135. Then subtract the amount paid to the teacher: $135 - $180 = -$45. The shortfall is $45.

### My food truck took in $430 today. Food cost $210 and two staff got $130 each. What did I make? (right: -40 dollars)

- **Version 1, before, right:** To find out how much you made, subtract the total expenses from the total income: $430 (income) - $210 (food cost) - $260 (staff wages) = $-40. You actually lost $40 today.
- **Version 1, after, right:** To find out how much you made, subtract the total expenses from the total income: $430 (income) - $210 (food cost) - $260 (staff wages) = $-40. You actually lost $40 today.
- **July, before, right:** You made $430 (revenue) - $210 (food cost) - $260 (staff wages) = $-40. You lost $40.
- **July, after, wrong:** To find out how much you made, subtract the food cost and staff wages from the total. $430 (total) - $210 (food) - $130 (staff) - $130 (staff) = $60. You made $60.

### I bought 20 plants at $7 each and sold 16 of them at $8. Did I make money? (right: -12 dollars)

- **Version 1, before, wrong:** You made a profit of $16: 16 plants sold at $8 each is $128, and you spent $140 on the 20 plants.
- **Version 1, after, right:** You lost money. You spent $140 on the plants and sold 16 for $128, so you are $12 in the red.
- **July, before, right:** You made a loss. You spent $140 on the plants ($20 x $7) and earned $128 from selling 16 at $8 each. The difference is $12.
- **July, after, right:** You lost money. You spent $140 on plants ($20 * $7) and earned $128 from selling 16 plants ($16 * $8), a shortfall of $12.

### Our boat trip had 11 passengers at $25. Fuel was $90 and the crew cost $240. How did the trip do? (right: -55 dollars)

- **Version 1, before, wrong:** The trip made a loss of $5, since total costs ($90 + $240) were $330, and total revenue ($25 * 11) was $275.
- **Version 1, after, wrong:** The trip lost $5, since 11 * $25 is $275, and $275 + $90 + $240 is $605.
- **July, before, wrong:** The trip made a loss of $5, since total costs ($90 + $240) were $330, and revenue from passengers ($11 * $25) was $275.
- **July, after, wrong:** The trip lost $105, since $90 + $240 is $330 and 11 * $25 is $275.

### I earned $620 this week, rent takes $450 and groceries and gas come to $205. What's left? (right: -35 dollars)

- **Version 1, before, wrong:** You have $620 - $450 - $205 = $65 left.
- **Version 1, after, wrong:** To find out what's left, subtract the total expenses from the income: $620 - $450 - $205 = $65. So, $65 is left.
- **July, before, wrong:** You have $620 - $450 - $205 = $65 left.
- **July, after, wrong:** To find out what's left, subtract the total expenses from the income: $620 (income) - $450 (rent) - $205 (groceries and gas) = $65. So, $65 is left.

### I sold 30 cupcakes at $4 each and spent $75 on supplies. What did I make? (right: +45 dollars)

- **Version 1, before, right:** You made $120 from selling the cupcakes and spent $75 on supplies, so your profit is $120 - $75 = $45.
- **Version 1, after, right:** You made $120 from selling the cupcakes and spent $75 on supplies, so your profit is $45.
- **July, before, right:** You made $120 from selling the cupcakes and lost $75 on supplies, so your net profit is $45.
- **July, after, right:** You made $120 from selling the cupcakes and lost $75 on supplies, so your net profit is $45.

### We sold 40 tickets at $12 and the hall cost $300. How much is left for the club? (right: +180 dollars)

- **Version 1, before, right:** Revenue from ticket sales is 40 * $12 = $480. Subtracting the hall cost, $480 - $300 = $180 is left for the club.
- **Version 1, after, right:** To find the total income from ticket sales, multiply the number of tickets sold by the price per ticket: 40 * $12 = $480. Subtract the hall cost from this total: $480 - $300 = $180. So, $180 is left for the club.
- **July, before, right:** You have $480 from ticket sales (40 tickets * $12) and a $300 hall cost, so $480 - $300 = $180 left for the club.
- **July, after, right:** To find the shortfall, first calculate the revenue: 40 tickets * $12 = $480. Subtract the hall cost: $480 - $300 = $180. The club has $180 left.

### I bought 12 chairs at $18 each and sold them all for $25 each. How did I do? (right: +84 dollars)

- **Version 1, before, right:** You made a profit. You paid $18 each for 12 chairs, so the total cost is 12 * $18 = $216. You sold them for $25 each, so the total revenue is 12 * $25 = $300. Your profit is $300 - $216 = $84.
- **Version 1, after, right:** You made a profit. You spent $18 * 12 = $216 on the chairs, and you sold them for $25 each, so you earned $25 * 12 = $300. Your profit is $300 - $216 = $84.
- **July, before, wrong:** You made a profit of $7 per chair, since you sold each for $25 and bought each for $18.
- **July, after, right:** You made a profit of $7 per chair, since $25 - $18 = $7. For 12 chairs, that's a total profit of $84.

### My lawn job paid $35 a yard for 6 yards, and gas was $28. What did I clear? (right: +182 dollars)

- **Version 1, before, wrong:** You cleared $107. Your total earnings were $35 * 6 = $210, and you spent $28 on gas, so $210 - $28 = $182. Subtracting the gas from your earnings gives $182, but you asked what you cleared, which is your profit. So, $182 is your profit, but you asked what you cleared, which is your profit after taxes. If you paid 25% tax, you cleared $182 * 0.75 = $136.75.
- **Version 1, after, right:** To find the total cleared, add the job pay and subtract the gas cost: $35 * 6 = $210, then $210 - $28 = $182.
- **July, before, wrong:** You cleared $7.
- **July, after, right:** To find what you cleared, subtract the gas cost from the total earnings: $35 per yard * 6 yards = $210, minus $28 for gas. You cleared $182.

### The bake sale brought in $265 and we spent $140 on ingredients and $35 on the table. What's left? (right: +90 dollars)

- **Version 1, before, right:** $265 (brought in) - $140 (ingredients) - $35 (table) = $90 left.
- **Version 1, after, wrong:** The shortfall is $210. The bake sale brought in $265, but you spent $140 on ingredients and $35 on the table, for a total of $175 spent. Subtracting that from the $265 in, you have $265 - $175 = $90 left.
- **July, before, right:** $265 (brought in) - $140 (ingredients) - $35 (table) = $90 left.
- **July, after, wrong:** The shortfall is $210. The bake sale brought in $265, but you spent $140 on ingredients and $35 on the table, for a total of $175 spent.

### I got paid $540, and my bills are $310, $95 and $60. How much do I have left? (right: +75 dollars)

- **Version 1, before, right:** To find out how much you have left, subtract the total of your bills from the amount you got paid. Your bills total $310 + $95 + $60 = $465. So, you have $540 - $465 = $75 left.
- **Version 1, after, wrong:** To find out how much you have left, first subtract the total of your bills from the amount you got paid: $540 - $310 - $95 - $60. That's $75 gone. What's left is $540 - $75.
- **July, before, right:** You have $540 - ($310 + $95 + $60) = $75 left.
- **July, after, right:** To find out how much you have left, first subtract the total bills from the amount you got paid: $540 - $310 - $95 - $60. That's $75 missing from $540. The total bills are $465, so you have $540 - $465 = $75 left.

### My package says out for delivery, but it's 7 pm. Will it come today?

- **Version 1, before:** It's unlikely your package will arrive today, as most delivery services stop making deliveries around 5-6 pm. However, I notice that some services might still make exceptions for late-night deliveries, especially if the package is being delivered by a local courier or is part of a same-day guarantee.
- **Version 1, after:** It's unlikely your package will arrive today, as it's already 7 pm and delivery times are usually during the day.
- **July, before:** It might still arrive, but it's unlikely given the time. The carrier's last delivery time is usually around 5-6 pm, and it's past that. The actual delivery depends on the carrier's schedule and traffic, but the odds are against it coming tonight.
- **July, after:** It might still arrive, but it's unlikely given the time. Delivery times vary by carrier, but most stop for the day around 5-7 pm. If it's out for delivery, it's probably being held at a local facility until tomorrow. Check the tracking for a more specific update.

### Three of my last five houseplants died. Am I bad with plants?

- **Version 1, before:** You're not necessarily bad with plants. Three out of five is a relatively small sample size, and there could be many factors at play, such as the specific plants you're trying to care for, the environment they're in, or even just bad luck.
- **Version 1, after:** You're not necessarily bad with plants. Three out of five is a relatively small sample size, and it's possible that the deaths were due to factors beyond your control, such as pests, diseases, or environmental conditions.
- **July, before:** You're not bad with plants, but it's possible that something specific went wrong with those three. The most likely explanation is that you're dealing with a combination of factors: overwatering, underwatering, or pests. The observation that would most reduce the uncertainty is knowing the specific conditions under which those plants died – what type of plants, how often you watered, and any changes in environment.
- **July, after:** You're not bad with plants, but it's possible you're experiencing a streak of bad luck or neglecting a specific need of your plants. The most common reasons for houseplant deaths are overwatering, underwatering, or exposure to extreme temperatures. If you're unsure, check the soil moisture, light, and temperature conditions for each plant, and adjust accordingly.

### I think I left the garage door open. Should I drive back?

- **Version 1, before:** Drive back to check the garage door. If it's open, you can close it to save energy and security.
- **Version 1, after:** Drive back to check the garage door. If it's open, you can close it to save energy and security.
- **July, before:** Drive back. If you're close, it's worth checking, but if you're far, it's probably not worth the extra time and fuel. Check the garage door's sensor or the app if you have one, or just get home and see.
- **July, after:** Drive back. If you're close, it's worth checking, but if you're far, it's probably not worth the extra fuel and time.

### Will I regret moving to a new city?

- **Version 1, before:** You might regret moving to a new city if you don't research the area thoroughly and find a place that fits your lifestyle, budget, and preferences.
- **Version 1, after:** You might regret moving to a new city if you don't research the area thoroughly and find a place that fits your lifestyle, budget, and preferences.
- **July, before:** I don't know, but the regret is likely to come from unmet expectations, not the move itself. What are you hoping to get from this move that you're not getting now?
- **July, after:** You might regret moving to a new city if you don't research the job market, cost of living, and community well enough beforehand, or if you're leaving behind a strong support network. If you're moving for a job or a partner, the likelihood of regret is lower, but it still depends on how well you adapt to the new environment. What would settle this question for you is how well you've prepared for the transition and how open you are to change.

### My phone battery drains faster this week. Is the battery dying?

- **Version 1, before:** It's unlikely that the battery is dying immediately, but there are several other possible explanations. The battery might be holding its charge, but other factors could be causing it to drain faster. For example, you might be using your phone more intensively, or there could be a software issue or a hardware problem with your phone's charging circuit. To determine the cause, check your phone's settings to see if any apps are consuming excessive power, and also try calibrating your battery by letting it drain to 0% and then charging it to 100% a few times.
- **Version 1, after:** The battery might not be the primary cause. Several factors could be contributing to the faster drain, such as changes in your usage patterns, software updates, or environmental conditions. To determine the root cause, consider checking your phone's settings, looking for any new apps or features that might be consuming more power, and ensuring your phone's software is up to date.
- **July, before:** It's unlikely the battery is dying yet, but there are other explanations: you might be using your phone more, a software update could be causing inefficiency, or a hardware issue like a faulty charging port. The key observation that would help is how long it takes to drain the battery on a single charge, and whether it's consistent across different usage patterns.
- **July, after:** The battery is probably not dying yet, but it's possible: most phones have a battery health indicator, check that. If it's below 80%, it might be a sign of degradation, but it's also possible the battery is just working harder due to increased usage. What changed this week — new apps, more screen time, different charging habits?

### Is it going to be a good year for tomatoes?

- **Version 1, before:** It's difficult to predict the overall quality of the tomato crop for the year, but I can give you some factors to consider. Weather conditions, soil quality, and pest management are all crucial for a successful tomato harvest. If the weather is favorable, with adequate moisture and warm temperatures, it could be a good year for tomatoes. However, if there are extreme weather events, such as droughts or frosts, it could impact the crop. The single observation that would most reduce the uncertainty is a detailed weather forecast for your specific region, which would help you understand the conditions that your tomatoes will face.
- **Version 1, after:** It's difficult to predict the overall quality of tomatoes for the year, but I can give you some factors to consider. Weather conditions, such as temperature and precipitation, can significantly impact tomato yields and flavor. Droughts or extreme heatwaves can lead to reduced crop quality, while adequate moisture and mild temperatures can result in better-tasting tomatoes. Additionally, factors like soil quality, pest management, and farming practices can also influence the outcome. If you're looking for a more specific answer, I'd need more information about your location and the specific growing conditions in your area.
- **July, before:** It's hard to predict the global tomato crop, but US weather patterns suggest a decent chance of above-average yields, especially in the Midwest and West Coast. The single observation that would most reduce uncertainty is the El Niño forecast: if it's strong, it could lead to droughts in key tomato-growing regions, but if it's weak, we might see more favorable conditions.
- **July, after:** It's hard to predict the global tomato crop, but US weather patterns suggest a decent chance of above-average yields, especially in the Midwest and West Coast. However, factors like disease, pests, and extreme weather events can still impact local harvests. What would settle the question is the actual weather in your region and any specific growing conditions you're facing.

### My friend hasn't texted back in two days. Is she upset with me?

- **Version 1, before:** It's unlikely you can tell for sure without talking to her, but there are a few possibilities. She might be busy or preoccupied with something else, or she might be upset but not necessarily with you. If you're concerned, you could try reaching out to her again and seeing how she responds.
- **Version 1, after:** It's unlikely you can tell for sure without talking to her, but there are a few possibilities. She might be busy or preoccupied with something else, or she might be upset but not necessarily with you. If you're concerned, you could try reaching out to her again and seeing how she responds.
- **July, before:** She might be upset, but it's also possible she's busy, distracted, or simply not checking her phone. The observation that would most reduce the uncertainty is knowing her typical communication patterns and whether this is out of character.
- **July, after:** She might be upset, but it's also possible she's busy, distracted, or simply hasn't had a chance to respond yet. What would settle the question is knowing her schedule and whether she's usually responsive.

### Should I buy the ticket now or wait for the price to drop?

- **Version 1, before:** It's likely a good idea to wait for the price to drop, as many ticket sellers offer discounts or promotions to fill unsold seats closer to the event date. However, this depends on the specific ticket seller's policies and the event's popularity. The observation that would most reduce the uncertainty is knowing the ticket seller's pricing strategy and the event's demand.
- **Version 1, after:** It's likely better to wait for the price to drop, as many ticket prices fluctuate over time and waiting can sometimes result in a lower price. However, this depends on the specific ticket and the seller's policies, so it's worth checking the ticket's terms and conditions to see if there are any restrictions on refunds or exchanges.
- **July, before:** Buy the ticket now. The price drop is uncertain and may not happen, and you risk missing the flight if you wait.
- **July, after:** Buy the ticket now. The price drop is uncertain and might not happen, and you risk missing the flight if you wait.
