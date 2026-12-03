## Dec 3

- The Ledger import uses engine tree `01d5171c`, report.py `31046ec954`, and import-data.mjs `393e28610c`. The importer records Git provenance and test integrity evidence. Replaying the previous importer on the same funnel commit produced identical tier assignments.

## Nov 25

- Kiro generated steering docs (product, tech, structure) from the repo.
- Kiro converted 5 rule specs into proper spec folders and found real gaps, including r004's use_2to3 check matching anywhere in setup.py, which weakened the test-edit guardrail.
- Created Kiro hooks: run tests on rule save; block any edit to test files.
