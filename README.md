# Data portfolio

Projects by a statistics graduate, each built around one real business question and public data.
The order is not random: I count what open junior data ads ask for and work down that list.

| Project | Question | Result | Skills |
| --- | --- | --- | --- |
| [1. When to buy](01-produce-prices) | Where can a hotel kitchen really save on fruit and vegetables? | The season moves a typical price 1.7x; a good forecast saves 1.2% | SQL, Python, forecasting, Excel, dashboard, Power BI |
| [2. Do easier matches keep players?](02-ab-test) | Should a game team spend effort on easier matches? | No: a match 10 points easier brings back about 1 extra player per 1,000, and the work needs 10 | A/B testing, statistics, SQL, Python, Excel |
| [3. Who should get a call?](03-who-to-call) (in progress) | Which 50 customers should a wholesaler call this month? | Plan, data model and tests are ready; the result comes next | SQL data model, customer analytics, Python |

## What the ads ask for

Share of ads that mention each skill, 28 December 2026: 339 junior jobs in Europe (internships left out) and 83 entry-level
jobs in Turkey. Script and full table: [`market-scan/`](market-scan).

| Skill | Europe | Turkey |
| --- | ---: | ---: |
| Reporting or dashboards | 64% | 80% |
| SQL | 63% | 36% |
| Python | 62% | 23% |
| Excel or MS Office | 34% | 64% |
| Power BI | 34% | 35% |
| Statistics (method or degree) | 34% | 39% |
| Data pipelines or modelling | 33% | 17% |
| Machine learning | 28% | 5% |

## How it is made

Pipeline code is written with an AI assistant (Claude) and tested. Every project has a `my-analysis/` folder for the part I
do by hand: SQL answers, interpretation, a Power BI report. Each README says who did what and how far my part is.

Code: MIT. Data keeps the licence of its source, named in each project.
