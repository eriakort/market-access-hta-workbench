# Market Access & HTA Strategy Workbench

Enhanced personal learning prototype for experienced HEOR / Market Access professionals.

**Focus drug:** Tirzepatide (Mounjaro / Zepbound) for obesity.

**Markets covered:** US, England (NICE), Scotland (SMC), Canada (CDA), France, Germany, Italy, Spain, Ireland.

## Modules

- **HTA Comparator** – Same clinical package mapped to 9 different payer systems (status, eligibility, thresholds, restrictions).
- **Price Threshold & ICER Calculator** – Compare a calculated ICER against country-specific benchmarks (or note where none exist).
- **BIM Simulator** – Interactive near-term budget impact / PMPM with uptake, discounts, and optional cost offsets.
- **ERP Cascade Simulator** – Model external reference pricing domino effects.
- **Launch Sequencing Sketch** – Simple heuristic for ordering markets.
- **Payer Objection Simulator** – Rule-based practice for common HTA challenges.

## Quick Start

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

All calculations are transparent and fully editable. Data is illustrative based on public HTA reports (2024–2026) and should be updated with your own research or local sources.
