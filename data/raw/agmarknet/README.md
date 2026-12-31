# Agmarknet Raw Data

## Dataset details

- Commodity: Potato
- State: Uttar Pradesh
- Reporting period: 2025-12-01 to 2026-11-30
- Data source: Agmarknet Daily Price Arrival Report
- Saved on: 2026-12-31

## Raw files

| File | Market | Records | Distinct reporting dates |
|---|---|---:|---:|
| potato_agra_raw.csv | Agra APMC | 309 | 309 |
| potato_farrukhabad_raw.csv | Farukhabad APMC | 369 | 331 |

## Data fields

- State/UT
- District
- Market
- Commodity Group
- Commodity
- Variety
- Grade
- Min Price
- Max Price
- Modal Price
- Price Unit
- Arrival Quantity
- Arrival Unit
- Arrival Date

## Units

- Prices: Rs./Quintal
- Arrival quantity: Metric Tonnes

## Validation observations

- Both files contain records across all 12 requested months.
- Agra: 309 reporting dates; 56 calendar dates without records.
- Farukhabad: 331 reporting dates; 34 calendar dates without records.
- Agra: zero duplicate arrival dates.
- Farukhabad: 38 additional rows across repeated dates, representing different variety records.
- Farukhabad: zero exact duplicate rows across the checked fields.
- No missing values were found in the earlier validation.
- Missing calendar dates are retained as reporting gaps, not filled with invented values.

## Raw data handling

These CSV files are original downloaded files. Do not edit, overwrite,
or remove records from them. Perform cleaning, aggregation, and unit
conversions only in separate processed datasets.

## Source URL

Add the exact Agmarknet report URL used for downloading the files.
