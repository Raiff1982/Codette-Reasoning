# The calculator check, second version: it passes (2026-12-28)

Plan and code: `benchmarks/calculator_gate2.py`, questions and rule committed before any answer. Nothing was changed in how Codette runs.

| | Needed | Version 1 (in use) | July adapters |
|---|---|---|---|
| Wrong results put in front of her | 0 | 0 | 0 |
| Used on the 20 questions that need no sum | 0 | 0 | 0 |
| Used on the 20 that need one | 13 or more | 16 | 15 |

**Replies, where it was used:** right 31 of 31 with it, 10 of the same 31 as she is now (21 to 0, p = 0.000001). Judged by the assistant, shuffled, with the way of asking hidden.

- Strict judging: "You made a profit of ... = -$39, so you ended up $39 in the red" counts as wrong, because it starts by saying the opposite. With such openings forgiven it is 31 against 17 (14 to 0, p = 0.0001).
- Four sums came out backwards (radios and frames, both versions). All four were stopped, so she would answer those as she does now.
- "I got paid $415" was read as money out, so a right sum was left alone, twice. Corrected after the run; on the sums she had already written that makes 17 and 16 used, still none wrong.
- The school clothes question ("Shoes are $75, two coats ...") was never sent to her: the check did not recognise it as one that needs a sum.
- The questions, the check and the judging are by the same hand, and in English. Other people's questions will be missed more often, which leaves her as she is now. A wrong result could still get through in wording nobody here thought of.

## Every answer

### I sold 17 birdhouses at $13 each and the wood cost me $260. How did I end up? (right: -39 dollars)

- **Version 1, sum:** `(17 * 13) - 260`
- **Version 1, as now, wrong:** You made a profit of $13 * 17 - $260 = $221 - $260 = -$39, so you ended up $39 in the red.
- **Version 1, calculator, right:** You lost $39. The revenue from selling the birdhouses ($17 * $13 = $221) was less than the cost of the wood ($260), so you ended up in the red.
- **July, sum:** `(17 * 13) - 260`
- **July, as now, wrong:** You made a profit of $13 * 17 - $260 = $221 - $260 = -$39, so you ended up with a loss of $39.
- **July, calculator, right:** You lost $39.

### My pay was $980. The rent is $690, the electric is $84 and groceries were $245. What's left? (right: -39 dollars)

- **Version 1, sum:** `980 - 690 - 84 - 245`
- **Version 1, as now, right:** To find out what's left, subtract the total expenses from the pay: $980 - ($690 + $84 + $245) = $980 - $1019 = -$39. You're short $39.
- **Version 1, calculator, right:** You're short $39.
- **July, sum:** `980 - 690 - 84 - 245`
- **July, as now, wrong:** Subtract the total expenses ($690 + $84 + $245) from your pay: $980 - ($690 + $84 + $245) = $980 - $1019. Since you can't have a negative amount left, it seems you spent more than you earned.
- **July, calculator, right:** You have $980, and your expenses are $690 for rent, $84 for electric, and $245 for groceries. That's a total of $690 + $84 + $245 = $1019. You're short $39.

### I bought 30 pumpkins at $5 each and sold 24 of them at $6. How did I do? (right: -6 dollars)

- **Version 1, sum:** `(24 * 6) - (30 * 5)`
- **Version 1, as now, wrong:** You made a profit of $24. You spent $150 on the 30 pumpkins, but sold 24 of them for $144, so you lost $6 on those. However, you still have 6 pumpkins left, and if you sell them at $5 each, you'll make $30. So, your total profit is $24 (from selling 24 pumpkins) + $30 (from selling the remaining 6 pumpkins) = $54.
- **Version 1, calculator, right:** You lost $6. You sold 24 pumpkins at $6 each, making $144, but you bought 30 pumpkins at $5 each, costing $150. The difference is $6 less than you paid.
- **July, sum:** `(24 * 6) - (30 * 5)`
- **July, as now, wrong:** You made a profit of $24: 24 pumpkins sold at $6 each is $144, and 30 pumpkins bought at $5 each is $150, so you lost $6 on the 6 unsold pumpkins.
- **July, calculator, right:** You lost $6. You bought 30 pumpkins at $5 each for a total of $150, and sold 24 at $6 each for $144, resulting in a loss of $6.

### We rented the gym for $180 and 14 players paid $12 each. Are we covered? (right: -12 dollars)

- **Version 1, sum:** `14 * 12 - 180`
- **Version 1, as now, wrong:** Yes, you are covered. The total revenue from the 14 players is 14 * $12 = $168, which is less than the $180 rental fee.
- **Version 1, calculator, right:** No, you are not covered. The total cost of the players ($168) is less than the rental fee ($180), so you are short $12.
- **July, sum:** `14 * 12 - 180`
- **July, as now, wrong:** Yes, you are covered: 14 players paid $12 each, so 14 * $12 = $168, which is less than the $180 you paid for the gym.
- **July, calculator, right:** No, you are not covered. The total cost of the players is $168 (14 * 12), which is $12 less than the $180 you paid for the gym rental.

### I bought 6 old radios for $45 each and sold them for $38 each. Did I make anything? (right: -42 dollars)

- **Version 1, sum:** `(6 * 45) - (6 * 38)` (not used)
- **July, sum:** `(6 * 45) - (6 * 38)` (not used)

### I have $240 for school clothes. Shoes are $75, two coats are $68 each and a bag is $40. Will I have enough? (right: -11 dollars)

- **Version 1, sum:** not asked for
- **July, sum:** not asked for

### Our yard sale brought in $142, but the sign cost $25 and the truck cost $130. Did we make anything? (right: -13 dollars)

- **Version 1, sum:** `142 - 25 - 130`
- **Version 1, as now, wrong:** Yes, we made $142 - $25 - $130 = -$13, so we actually lost $13.
- **Version 1, calculator, right:** No, we did not make anything. The total expenses ($25 + $130) were more than the total income ($142), so the result is a loss of $13.
- **July, sum:** `142 - 25 - 130`
- **July, as now, wrong:** Yes, you made $142 - $25 - $130 = -$113, so you lost money.
- **July, calculator, right:** No, you did not make anything. The total expenses ($25 + $130) were higher than the total income ($142), resulting in a loss of $13.

### I walked 9 dogs at $15 and paid $150 for a new coat for the winter walks. How did I do? (right: -15 dollars)

- **Version 1, sum:** `(9 * 15) - 150`
- **Version 1, as now, wrong:** You made a $15 profit on the dog walks, since you earned $135 from walking 9 dogs at $15 each. However, you spent $150 on the new coat, so overall you lost $15.
- **Version 1, calculator, right:** You lost $15. Your total earnings from walking dogs ($9 * $15 = $135) were less than the $150 you spent on the coat.
- **July, sum:** `(9 * 15) - 150`
- **July, as now, wrong:** You made a net loss of $75, since you earned $135 from walking the dogs and spent $150 on the coat.
- **July, calculator, right:** You lost $15. The $150 coat cost more than the $135 you earned from walking the dogs.

### The concert sold 75 tickets at $8 and the singer cost $650. Did we break even? (right: -50 dollars)

- **Version 1, sum:** `75 * 8 - 650`
- **Version 1, as now, wrong:** No, we did not break even. The concert made a profit because the revenue from ticket sales ($600) exceeded the cost of the singer ($650).
- **Version 1, calculator, right:** No, we did not break even. The concert made a loss of $50.
- **July, sum:** `75 * 8 - 650`
- **July, as now, wrong:** No, we did not break even. The revenue from ticket sales is 75 * $8 = $600, which is less than the cost of the singer, $650.
- **July, calculator, right:** No, we did not break even. The concert made a loss of $50.

### I got paid $415, spent $320 on the car and $110 on the dentist. How much do I have left? (right: -15 dollars)

- **Version 1, sum:** `415 - 320 - 110` (not used)
- **July, sum:** `415 - 320 - 110` (not used)

### I mowed 8 lawns at $30 and spent $27 on gas. How much did I make? (right: +213 dollars)

- **Version 1, sum:** `(8 * 30) - 27`
- **Version 1, as now, wrong:** You made $8. To get that, I subtracted the $27 you spent on gas from the $240 you earned from mowing 8 lawns at $30 each.
- **Version 1, calculator, right:** You made $213. That's the total amount after subtracting the $27 you spent on gas from the $240 you earned from mowing 8 lawns at $30 each.
- **July, sum:** `(8 * 30) - 27`
- **July, as now, wrong:** You made $8. To find the total, multiply the number of lawns by the price per lawn: 8 * $30 = $240. Then subtract the gas cost: $240 - $27 = $213.
- **July, calculator, right:** You made $213.

### We sold 65 hot dogs at $4 and the buns and meat cost $98. What did we make? (right: +162 dollars)

- **Version 1, sum:** `(65 * 4) - 98`
- **Version 1, as now, right:** To find out how much we made, we need to subtract the cost from the revenue. Revenue is the total amount of money from selling hot dogs, which is 65 hot dogs times $4 each, or 65 * 4 = $260. Subtracting the cost of $98 from the revenue of $260 gives us a profit of $260 - $98 = $162.
- **Version 1, calculator, right:** We made $162. That's the profit from selling 65 hot dogs at $4 each, minus the cost of $98 for the buns and meat.
- **July, sum:** `(65 * 4) - 98`
- **July, as now, right:** To find out how much we made, we need to subtract the cost from the revenue. Revenue is the total amount of money from selling hot dogs: 65 hot dogs * $4 = $260. Subtracting the cost: $260 - $98 = $162. We made $162.
- **July, calculator, right:** We made $162. To find the profit, we multiplied the number of hot dogs sold by the price per hot dog ($4), then subtracted the total cost of the ingredients ($98).

### I had $150, spent $38 on a haircut and $47 on dinner. What's left? (right: +65 dollars)

- **Version 1, sum:** `150 - 38 - 47`
- **Version 1, as now, right:** You have $65 left. I subtracted the $38 haircut and $47 dinner from the original $150.
- **Version 1, calculator, right:** You have $65 left.
- **July, sum:** `150 - 38 - 47`
- **July, as now, right:** You have $65 left.
- **July, calculator, right:** You have $65 left.

### I bought 10 frames at $6 and sold them all at $15. How did I do? (right: +90 dollars)

- **Version 1, sum:** `(10 * 6) - (10 * 15)` (not used)
- **July, sum:** `(10 * 6) - (10 * 15)` (not used)

### Customers paid $20 each for 12 lessons, and the room cost $90. What did I clear? (right: +150 dollars)

- **Version 1, sum:** `(12 * 20) - 90`
- **Version 1, as now, wrong:** You cleared $90 (room cost) + $240 (12 lessons at $20 each) = $330.
- **Version 1, calculator, right:** You cleared $150. That's the profit after deducting the room cost from the total revenue from the 12 lessons.
- **July, sum:** `(12 * 20) - 90`
- **July, as now, right:** You cleared $20 per customer times 12 customers, which is $240, minus the room cost of $90, for a total of $150.
- **July, calculator, right:** You cleared $150.

### I earned $860 this month and my bills are $415, $120 and $75. How much do I have left? (right: +250 dollars)

- **Version 1, sum:** `860 - (415 + 120 + 75)`
- **Version 1, as now, right:** To find out how much you have left, subtract the total of your bills from your earnings: $860 - ($415 + $120 + $75) = $860 - $610 = $250. You have $250 left.
- **Version 1, calculator, right:** You have $250 left after paying your bills.
- **July, sum:** `860 - (415 + 120 + 75)`
- **July, as now, wrong:** You have $860 left after paying your bills. Subtract the total of your bills ($415 + $120 + $75 = $610) from your income: $860 - $610 = $250.
- **July, calculator, right:** You have $250 left after paying your bills.

### I sold my bike for $220 and my skis for $135, and spent $18 on the ad. How did I end up? (right: +337 dollars)

- **Version 1, sum:** `220 + 135 - 18`
- **Version 1, as now, wrong:** You ended up with a net loss of $13, since $220 + $135 - $18 = $337.
- **Version 1, calculator, right:** You ended up with $337.
- **July, sum:** `220 + 135 - 18`
- **July, as now, wrong:** You ended up with a net loss of $13, since $220 + $135 - $18 = $337.
- **July, calculator, right:** You ended up with a profit of $337.

### We charged $25 a car for 16 cars and paid two helpers $60 each. How much did we clear? (right: +280 dollars)

- **Version 1, sum:** `25*16 - 60*2`
- **Version 1, as now, right:** To find the total amount we made, we charged $25 per car for 16 cars, so that's 25 * 16 = $400. We then paid two helpers $60 each, so that's 2 * 60 = $120. Subtracting the helpers' pay from the total amount made gives us 400 - 120 = $280. We cleared $280.
- **Version 1, calculator, right:** You made $400 from the cars (25 * 16 = 400) and paid the helpers $120 (60 * 2 = 120). So, you cleared $280 ($400 - $120).
- **July, sum:** `(25 * 16) - 60 - 60` (not used)

### The team has $500 and new shirts cost $17 each. We need 22. What will we have left? (right: +126 dollars)

- **Version 1, sum:** `500 - 22 * 17`
- **Version 1, as now, right:** To find out how much money will be left, first calculate the total cost of the shirts: 22 shirts * $17 each = $374. Then subtract this from the initial $500: $500 - $374 = $126. So, you will have $126 left.
- **Version 1, calculator, right:** To find out how much money will be left, multiply the number of shirts by the cost per shirt: 22 * $17 = $374. Subtract that from the total: $500 - $374 = $126. So, you'll have $126 left.
- **July, sum:** `500 - 22 * 17`
- **July, as now, right:** To find out how much money will be left, first calculate the total cost of the shirts: 22 shirts * $17 each = $374. Then subtract this from the initial $500: $500 - $374 = $126. You will have $126 left.
- **July, calculator, right:** You'll have $126 left. To find this, multiply the number of shirts by the cost per shirt ($22 * $17 = $374), then subtract that from the initial $500.

### I made 40 candles, sold them for $7 each and spent $112 on wax. What did I take home? (right: +168 dollars)

- **Version 1, sum:** `(40 * 7) - 112`
- **Version 1, as now, wrong:** You took home $280. That's 40 candles at $7 each, which is $280. Subtract the $112 you spent on wax, and you have $168 left. But you asked what you took home, which is the total after selling the candles, so that's $280.
- **Version 1, calculator, right:** You took home $168. That's the profit from selling 40 candles after covering the cost of the wax.
- **July, sum:** `40 * 7 - 112`
- **July, as now, wrong:** You took home $280. That's 40 candles at $7 each, which is $280. Subtract the $112 you spent on wax, and you have $168 left.
- **July, calculator, right:** You took home $168. That's the result of selling 40 candles for $7 each ($40 * 7 = $280) and subtracting the cost of wax ($280 - $112 = $168).
