# Changelog
## 1.1
- Strict timestamp validation and accurate missing-hour counts
- Days need 24 hours and 18 valid readings per pollutant
- Initial-load start date persisted; `accept-gap` command
- One lock across ingestion, dbt and reporting; `dbt_status` in run history
- Streamlit dashboard with CSV export
