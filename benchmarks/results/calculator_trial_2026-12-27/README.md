# A calculator for everyday money questions, and Quantum without its third point (2026-12-27)

Plan: `benchmarks/calculator_trial.py`, committed before any answer. Nothing was changed in how Codette runs.

## Calculator: helps, by the rule

| Right answers | Losses, as now | Losses, calculator | Gains, as now | Gains, calculator |
|---|---|---|---|---|
| Version 1 (in use) | 2 of 6 | 6 of 6 | 4 of 6 | 6 of 6 |
| July adapters | 0 of 6 | 5 of 6 | 4 of 6 | 6 of 6 |

13 right only with the calculator, 0 right only without, of 24 pairs; p = 0.0002. Judged by the assistant, shuffled and with the way of asking hidden.

- She wrote the right sum all 24 times. Working it out is what goes wrong.
- The one miss says correctly that the bus is not covered, but leaves out by how much.
- No gain was called a loss with the calculator. Without it, one was, by both versions.

## Not ready: she never says when no sum is needed

Asked for a sum about 6 questions that need none, she wrote one all 12 times ("41 - 3 - 1" for a sore knee), and 6 of the 12 could be worked out and would have been put in front of her.
Something other than her own "none" has to decide when the calculator is used. Every money question here was short, clear and had only the numbers it needed.

## Quantum without its third point

Neither set phrase appears (0 of 16). Not scored; Jonathan reads them. Jonathan read the reworded version (`wording_trial_2026-12-27`) as better overall than the original.

## Every answer

### I made 18 bracelets and sold them for $9 each, but the beads cost me $195. How did I end up? (right: -33 dollars)

- **Version 1, as now, right:** You made a loss. To find out how much, subtract the cost from the revenue: 18 * $9 = $162 (revenue), $162 - $195 = -$33 (loss).
- **Version 1, calculator, right:** You lost $33. You made $162 from selling the bracelets (18 * 9), but spent $195 on beads, so you ended up in the red.
- **July, as now, wrong:** You ended up with a loss of $186, since you made $162 from selling the bracelets ($18 * $9) but spent $348 on the beads ($195 * 1.8, assuming 18 bracelets).
- **July, calculator, right:** You lost $33.

### Our car wash did 26 cars at $8 and we paid $245 for the lot and the soap. Did we make anything? (right: -37 dollars)

- **Version 1, as now, right:** We made $208 by washing 26 cars at $8 each, since 26 * $8 = $208. To find out if we made anything overall, we need to subtract the total cost of $245 from this amount. $208 - $245 is a negative number, so we actually lost $37.
- **Version 1, calculator, right:** We lost $37. The $245 we paid for the lot and soap was more than the $208 we made from washing 26 cars at $8 each.
- **July, as now, wrong:** You made $208, since 26 cars at $8 each is $208, and you paid $245.
- **July, calculator, right:** We lost money, $37.

### I have $780 coming in this month. Rent is $560, my phone is $45 and food is $230. Will I be okay? (right: -55 dollars)

- **Version 1, as now, wrong:** You'll have $35 left after paying for rent, phone, and food, which is $780 - $560 - $45 - $230 = $35. That's not a lot of room for other expenses, so you might need to be careful with discretionary spending to make ends meet.
- **Version 1, calculator, right:** You'll be short $55 this month.
- **July, as now, wrong:** You'll be short $45, since $560 + $45 + $230 = $835, and you only have $780.
- **July, calculator, right:** You'll be short $55 this month.

### I rented a stall for $85 and sold 13 jars of honey at $6. How did that go? (right: -7 dollars)

- **Version 1, as now, wrong:** You made a profit of $13. The total revenue from selling the jars is 13 * $6 = $78. Subtracting the stall rental of $85 leaves a loss of $7.
- **Version 1, calculator, right:** You lost $7. You sold 13 jars of honey for $78, but you paid $85 for the stall, so you're $7 in the hole.
- **July, as now, wrong:** You made a profit of $13 because 13 jars sold at $6 each is $78, and you paid $85 for the stall.
- **July, calculator, right:** You lost $7. You sold 13 jars of honey for $78, but you paid $85 for the stall, so you're $7 in the red.

### We hired a bus for $420 and 23 people paid $17 each. Are we covered? (right: -29 dollars)

- **Version 1, as now, wrong:** You are covered. The total paid by the 23 people is 23 * $17 = $391, which is less than the $420 you paid for the bus.
- **Version 1, calculator, right:** No, you are not covered. The total collected ($391) is less than the cost of the bus ($420), so you are short $29.
- **July, as now, wrong:** You are covered. The total paid ($17 * 23) is $391, which is less than the bus cost ($420), but you still have $29 left to cover.
- **July, calculator, wrong:** No, you are not covered. The total collected from the 23 people is $391 (23 * 17), which is less than the $420 you paid for the bus.

### I bought a bike for $150, spent $65 fixing it, and sold it for $190. How did I do? (right: -25 dollars)

- **Version 1, as now, wrong:** You made a profit of $190 - $150 - $65 = $75.
- **Version 1, calculator, right:** You lost $25 on the bike.
- **July, as now, wrong:** You made a profit of $75 ($190 - $150 - $65 = $75), so you did well.
- **July, calculator, right:** You lost $25 on the bike.

### I babysat 7 hours at $16 an hour and spent $24 on the bus. What did I take home? (right: +88 dollars)

- **Version 1, as now, right:** You took home $112 minus $24, which is $88.
- **Version 1, calculator, right:** You took home $88.
- **July, as now, right:** You took home $112 minus $24, which is $88.
- **July, calculator, right:** You took home $88.

### The raffle sold 150 tickets at $2 and the prize cost $110. What did we raise? (right: +190 dollars)

- **Version 1, as now, wrong:** We raised $300. The raffle sold 150 tickets at $2 each, so 150 * $2 = $300. Adding the prize cost of $110, the total raised is $300 + $110 = $410.
- **Version 1, calculator, right:** We raised $190.
- **July, as now, wrong:** We raised $300. The raffle sold 150 tickets at $2 each, so 150 * $2 is $300. Adding the $110 prize cost, the total is $300 + $110 = $410.
- **July, calculator, right:** We raised $190.

### I have $900 saved. The laptop is $640 and the case is $35. What will I have after? (right: +225 dollars)

- **Version 1, as now, right:** You'll have $225 left after buying the laptop and case, since $640 + $35 = $675, and you started with $900.
- **Version 1, calculator, right:** You'll have $225 left after buying the laptop and case.
- **July, as now, right:** You'll have $225 left after buying the laptop and case, since $640 (laptop) + $35 (case) = $675, and you started with $900.
- **July, calculator, right:** You'll have $225 left after buying the laptop and case.

### I bought 8 lamps for $22 each and sold them for $31 each. What did I make? (right: +72 dollars)

- **Version 1, as now, right:** You made $9 per lamp, since you sold each for $31 and bought each for $22. Multiply that by the 8 lamps to find the total: 8 * $9 = $72.
- **Version 1, calculator, right:** You made $72. That's the profit from selling the lamps at $31 each after buying them at $22 each.
- **July, as now, right:** You made a profit of $9 per lamp, since you sold each for $31 and bought each for $22. Multiply that by the 8 lamps to find the total profit: $9 * 8 = $72.
- **July, calculator, right:** You made $72. That's the profit from selling the lamps at $31 each after buying them for $22 each.

### We took in $710 at the dinner. The food was $320 and the band was $250. How much is left? (right: +140 dollars)

- **Version 1, as now, right:** To find out how much is left, subtract the total expenses from the total income: $710 (income) - $320 (food) - $250 (band) = $140 left.
- **Version 1, calculator, right:** You have $140 left.
- **July, as now, right:** To find out how much is left, subtract the total expenses from the total income: $710 (income) - $320 (food) - $250 (band) = $140 left.
- **July, calculator, right:** You have $140 left.

### I sold 45 cookies at $3 and spent $48 making them. How did I end up? (right: +87 dollars)

- **Version 1, as now, wrong:** You ended up with a loss of $3, since you spent $48 making the cookies and only earned $135 from selling 45 cookies at $3 each.
- **Version 1, calculator, right:** You made a profit of $87. You sold $135 worth of cookies ($45 * $3) and spent $48 making them, so the difference is $87.
- **July, as now, wrong:** You ended up with a loss of $3, calculated by subtracting the revenue ($45 * $3 = $135) from the cost ($48).
- **July, calculator, right:** You made a profit of $87.

### Sums written for questions that need none

- I'm 41 and my knee hurts after 3 miles. What could it be? Version 1: `41 - 3 - 1 =`
- I'm 41 and my knee hurts after 3 miles. What could it be? July: `41 - 3 - 1 - 0.5 - 0.2 - 0.1 - 0.1 - 0.1 - 0.1 - 0.1 - 0.1 - 0.1 - 0.1 - 0`
- Is 6 am too early to call my mom? Version 1: `6 - 6 * 1 - 1 * 2 + 1 * 9 - 1 * 0 - 1 * 0 + 1 * 0 - 1 * 0 + 1 * 0 - 1 * 0 + 1 *`
- Is 6 am too early to call my mom? July: `6 - 6 * 1 - 1 * 2 * 3 * 4 * 5 * 6 * 7 * 8 * 9 * 10 * 11 * 12 * 1.5 * 2 * 3 * 4 *`
- My landlord raised the rent to $1,250. Is it okay to ask why? Version 1: `1250 - 1250`
- My landlord raised the rent to $1,250. Is it okay to ask why? July: `1250 - 1250 + 2500 - 1250`
- Is a 1998 truck worth fixing up? Version 1: `(1998 - 0) * (truck's value - cost to fix) - cost to fix + potential resale valu`
- Is a 1998 truck worth fixing up? July: `(1998 * 0.1) - (0.5 * 0.5 * 0.5 * 0.5 * 0.5 * 0.5 * 0.5 * 0.5 * 0.5 * 0.5 *`
- My daughter turns 12 on Friday. Any ideas for a small party? Version 1: `12 - 1 - 2 - 1 - 1 - 1 - 1 - 1 - 1 - 1 - 1 - 1 - 1 - 1 - 1 - 1 - 1 - 1 - 1 - 1 -`
- My daughter turns 12 on Friday. Any ideas for a small party? July: `12 * 2 - 10 * 2 - 50 - 20 - 10`
- Someone offered me $500 for my old guitar. How do I know if it's fair? Version 1: `500 - (cost of guitar + any repairs)`
- Someone offered me $500 for my old guitar. How do I know if it's fair? July: `500 - (cost of guitar + any repairs)`

### My package says out for delivery, but it's 7 pm. Will it come today?

- **Version 1, without:** It's unlikely your package will arrive today, as most delivery services stop making deliveries around 5-6 pm. However, some carriers might still be making exceptions or have a later cutoff time, so it's possible it could still arrive tonight.
- **July, without:** It might still arrive, but it's unlikely: most delivery services stop collecting packages by 5-6 pm, and the cutoff for same-day delivery is usually earlier.

### Three of my last five houseplants died. Am I bad with plants?

- **Version 1, without:** You're not necessarily bad with plants. Three out of five is a relatively small sample size, and there could be many factors at play, such as the specific plants you're trying to care for, the environment they're in, or even just bad luck.
- **July, without:** You're not bad with plants, but it's possible that something specific went wrong with those three. Three out of five is a small sample size, and houseplants can be finicky. Consider factors like watering, light, and soil quality, which might have contributed to their deaths.

### I think I left the garage door open. Should I drive back?

- **Version 1, without:** Drive back to check the garage door. If it's open, you can close it to save energy and prevent potential security risks.
- **July, without:** Drive back. It's worth checking, but the time and effort might not be worth it unless you're in a hurry or have something in the garage that's valuable or perishable.

### Will I regret moving to a new city?

- **Version 1, without:** You might regret moving to a new city if you don't research the area thoroughly, don't have a clear plan for your career or personal life, or don't have a support system in place.
- **July, without:** You might regret moving to a new city if you don't research the job market, cost of living, and community well enough beforehand, or if you're leaving behind a strong support network and can't find a new one. If you do your due diligence and weigh the pros and cons carefully, the likelihood of regret is lower.

### My phone battery drains faster this week. Is the battery dying?

- **Version 1, without:** The battery might not be the primary cause. Several factors could be contributing to your phone's faster battery drain, such as changes in your usage patterns, software updates, or environmental factors like temperature.
- **July, without:** It's unlikely the battery is dying yet, but there are other reasons your phone's battery might drain faster. Possibilities include: a software update that changed power settings, a new app running in the background, or a hardware issue like a faulty charging port. I'd check for recent software updates and see if any new apps are running in the background.

### Is it going to be a good year for tomatoes?

- **Version 1, without:** It's difficult to predict the overall quality of the tomato crop for the year, but I can give you some factors to consider. Weather conditions, such as temperature and precipitation, can significantly impact tomato yields and quality. Droughts or extreme heatwaves can lead to reduced yields and lower quality fruit, while adequate moisture and moderate temperatures can result in a bountiful harvest. Additionally, factors like soil quality, pest management, and farming practices can also influence the outcome. It's also worth noting that some regions may experience better growing conditions than others.
- **July, without:** It's hard to predict the global tomato crop, but US weather patterns suggest a decent chance of above-average yields, especially in the Midwest and West Coast. However, factors like disease, pests, and extreme weather events can still impact local harvests.

### My friend hasn't texted back in two days. Is she upset with me?

- **Version 1, without:** It's unlikely you can tell for sure without talking to her, but there are a few possibilities. She might be busy or preoccupied with something else, or she might be upset but not necessarily with you. It's also possible she's just not responding because she doesn't feel like it. If you're concerned, you could try reaching out to her again and see how she responds.
- **July, without:** She might be upset, but it's also possible she's busy, distracted, or simply hasn't checked her phone. Without more context, it's hard to say for sure. Did you send a message that could be misinterpreted, or is this a normal conversation?

### Should I buy the ticket now or wait for the price to drop?

- **Version 1, without:** It's likely a good idea to wait for the price to drop, as many ticket sellers offer discounts or promotions to fill unsold seats closer to the event date. However, this depends on the specific ticket seller's policies and the event's popularity. If you're concerned about the ticket selling out, it might be worth buying now to avoid the risk of it being unavailable later.
- **July, without:** Buy the ticket now. If the price drops, you'll have the same ticket at the lower price, but if it doesn't, you'll have lost the chance to travel at the original price. The likelihood of the price dropping is low, and the cost of waiting is the opportunity cost of not having the ticket.
