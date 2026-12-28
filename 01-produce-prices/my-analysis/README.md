# My part

The pipeline in `src/` was built with an AI assistant (see the project README). This folder is for the part I do by hand:
five SQL answers, a few notes and a Power BI report on the same database. The question files are there from the start; an
answer counts once `check.py` ticks it. **In progress: 0 of 5.**

| File | Question | Skill |
| --- | --- | --- |
| `q1.sql` | Weekly tomato price in 2025, in date order | filter, join, sort |
| `q2.sql` | The ten dearest products sold by the kilo in 2025 | aggregate, limit |
| `q3.sql` | Median 2025 price per product group, and how many products each group has | group by |
| `q4.sql` | The five sharpest week-on-week rises of tomato, 2019 to 2025 | window function |
| `q5.sql` | For each month of 2025, the number of products cheaper than in the same month of 2024 | two aggregates joined |
| `notes.md` | What was behind three of the big price jumps | interpretation |
| `report.pbix` | Power BI report on `data/powerbi/` | data model, DAX |

`practice.ipynb` runs in Google Colab without installing anything. `python my-analysis/check.py` compares each answer with the expected result and prints a tick or a hint.
