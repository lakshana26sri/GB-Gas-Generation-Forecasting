# Data sources and boundaries

## Elexon generation and forecasts

- FUELHH: [half-hourly generation outturn by fuel type](https://bmrs.elexon.co.uk/api-documentation/endpoint/datasets/FUELHH). It is operational metered generation, not a complete national demand measure. Embedded generation can be missing, flows can be signed, and data may be revised.
- NDF and DGWS: [Elexon API documentation](https://developer.data.elexon.co.uk/) provides national demand and day-ahead wind/solar forecast data. The forecasting analysis selects records by the previous day's 18:00 UK cutoff. These products have different boundaries. Residual demand is an indicator, not a reconciled electricity balance.
- MID: [Elexon market-index information](https://bmrs.elexon.co.uk/balancing) describes short-term market index prices from appointed providers. The app selects APXMIDP with positive volume, aligning by settlement date and period. It does not equate this series to a day-ahead power price or validate the gas stack against a like-for-like price. Missing periods are not filled, and data can be revised.

The repository includes a 1–7 September 2026 FUELHH example and derived research results. Raw year-audit API responses are omitted from Git to keep the repository lightweight; `scripts/year_backtest.py` can recreate them. Future retrievals may differ if the source data change. For the publication-time audit and exclusions, see [year_audit.md](year_audit.md).

Contains BMRS data © Elexon Limited copyright and database right 2025–2026. Elexon BMRS data is subject to the [BMRS data licence](https://www.elexon.co.uk/bsc/data/balancing-mechanism-reporting-agent/copyright-licence-bmrs-data/) and API use is subject to [Elexon's API terms](https://www.elexon.co.uk/bsc/data/balancing-mechanism-reporting-agent/copyright-licence-use-bmrs-api/). This is an independent project; Elexon does not endorse it.

## Model assumptions

The gas fleet efficiencies, capacities, variable costs, emissions intensities, fuel/carbon prices and scarcity value are illustrative. They are not plant-level calibrated historical values. The gas-stack cost proxy is not an observed market price, and battery cashflow calculated from it is not realised revenue. Published reliable time-aligned fuel/carbon prices and plant availability were not established for this portfolio; the app does not imply that they were.
