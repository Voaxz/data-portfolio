# My part

The pipeline in `src/` was built with an AI assistant (see the project README). This folder is for the part I do by hand: five SQL
answers, a test in R, a written readout and a one-page Excel summary. The question files are there from the start; an answer
counts once `check.py` ticks it. **Not started yet: 0 of 5 SQL answers.**

| File | Question | Skill |
| --- | --- | --- |
| `q1.sql` | Games, share ended by the clock and length, per time control | group by, share of a condition |
| `q2.sql` | How much higher is White's rating, in 2013 and in 2019? | one query over two periods, interpretation |
| `q3.sql` | After a win, a draw, a loss: who changes the time control next? | `lead`, and where to filter |
| `q4.sql` | How many sessions, and how long, with a 30-minute break? | `lag` and a running sum |
| `q5.sql` | Who comes back the next day, by games played today? | CTEs, left join, `case` |
| `return_test.R`, `r_result.txt` | Is the difference in q5 larger than chance? | `prop.test`, interval |
| `notes.md` | A five-point test readout | interpretation |
| `summary.xlsx` | q3 on one page: table, chart, one sentence for a manager | Excel |

`practice.ipynb` runs in Google Colab without installing anything. `python my-analysis/check.py` prints a tick or a hint for
each answer. It stores only fingerprints of the expected results, so the answers are not in this repository.
