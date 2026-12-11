# Project 1: Replicate & Critique a Published Obesity CEA

## Real-world grounding
NICE TA1026 (tirzepatide for obesity) or a similar public appraisal.

## Decision problem to reconstruct
- Perspective: NHS and Personal Social Services
- Comparators: lifestyle intervention / other GLP-1s
- Time horizon: lifetime
- Discount rate: 3.5%
- Key structural issues: weight regain after stopping treatment, half-cycle correction, utility mapping from BMI

## Data stubs (illustrative)
- Baseline BMI: 38
- Mean weight loss at 1 year (intervention): 15%
- Mean weight loss at 1 year (comparator): 3%
- Annual discontinuation: 20%
- Utility gain per BMI unit lost: 0.005 (example)

## Sub-tasks
1. Write the decision problem in one paragraph before opening any model.
2. List the three structural assumptions you expect will matter most.
3. Build a simple 2- or 3-state model using the Markov skeleton.
4. Run one-way sensitivity on weight regain and discontinuation.
5. Identify one assumption that could move the ICER across the NICE threshold.

## Understanding questions
- Why did the committee focus on weight regain?
- What would change if treatment were assumed to be lifelong?
