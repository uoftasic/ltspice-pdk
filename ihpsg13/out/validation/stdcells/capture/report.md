# DFRBP_1 data capture at TT

Each trial resets and preloads the cell. Data changes once near the next rising clock.
Offset is data midpoint minus clock midpoint. Negative means data changed first.
Q and Q_N are checked 900 ps later against the 20% and 80% thresholds. A question mark means unresolved.
Conditions are 27 C, 1.5 V, 50 ps edges, 5 fF per output and a 5 ps maximum step.
The transition between new and old is a capture boundary. It does not establish setup or hold specifications.

| Data edge | Offset (ps) | PSP | LTspice |
| --- | ---: | --- | --- |
| rise | -250 | new | new |
| rise | -225 | new | new |
| rise | -200 | new | new |
| rise | -175 | new | new |
| rise | -150 | new | new |
| rise | -125 | new | new |
| rise | -100 | new | new |
| rise | -75 | new | new |
| rise | -50 | old | old |
| rise | -25 | old | old |
| rise | 0 | old | old |
| rise | 25 | old | old |
| rise | 50 | old | old |
| rise | 75 | old | old |
| rise | 100 | old | old |
| rise | 125 | old | old |
| rise | 150 | old | old |
| fall | -250 | new | new |
| fall | -225 | new | new |
| fall | -200 | new | new |
| fall | -175 | new | new |
| fall | -150 | new | new |
| fall | -125 | new | new |
| fall | -100 | new | new |
| fall | -75 | new | new |
| fall | -50 | old | old |
| fall | -25 | old | old |
| fall | 0 | old | old |
| fall | 25 | old | old |
| fall | 50 | old | old |
| fall | 75 | old | old |
| fall | 100 | old | old |
| fall | 125 | old | old |
| fall | 150 | old | old |
