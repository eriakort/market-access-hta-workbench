# Project 2: Oncology Partitioned Survival

## Real-world grounding
Any public oncology appraisal with published OS/PFS curves.

## Illustrative data stub
- Median OS (intervention): 18 months
- Median OS (comparator): 12 months
- Median PFS (intervention): 8 months
- Median PFS (comparator): 5 months

## Sub-tasks
1. Digitize or approximate the KM curves.
2. Fit exponential and Weibull curves; choose a base case and justify it.
3. Build a simple partitioned survival model (OS, PFS, on-treatment).
4. Test the impact of truncating extrapolation at 5 vs 10 years.
5. Write a short defense of your extrapolation choice.

## Understanding questions
- Why is partitioned survival often preferred over Markov in oncology?
- How does immature data affect long-term ICER estimates?
