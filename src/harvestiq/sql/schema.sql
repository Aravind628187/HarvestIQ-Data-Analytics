-- Typed internal tables, exported to typed Parquet only after invariant checks.
CREATE TABLE ingest_manifest (
 file_id VARCHAR PRIMARY KEY, filename VARCHAR UNIQUE NOT NULL, period VARCHAR UNIQUE NOT NULL,
 sha256 VARCHAR NOT NULL, raw_count INTEGER NOT NULL CHECK(raw_count > 0),
 rules_version VARCHAR NOT NULL, run_id VARCHAR NOT NULL, ingested_at TIMESTAMPTZ NOT NULL,
 status VARCHAR NOT NULL CHECK(status = 'validated')
);
CREATE TABLE row_audit (
 source_row_id VARCHAR PRIMARY KEY, file_id VARCHAR NOT NULL REFERENCES ingest_manifest(file_id),
 row_no INTEGER NOT NULL CHECK(row_no > 0),
 disposition VARCHAR NOT NULL CHECK(disposition IN ('excluded','used_flagged','used_unflagged')),
 reason_codes JSON NOT NULL, material_codes JSON NOT NULL, exclusion_codes JSON NOT NULL,
 UNIQUE(file_id,row_no), CHECK(disposition <> 'excluded' OR json_array_length(exclusion_codes) > 0),
 CHECK(disposition <> 'used_flagged' OR json_array_length(material_codes) > 0),
 CHECK(disposition <> 'used_unflagged' OR json_array_length(material_codes) = 0)
);
CREATE TABLE dim_farmer (farmer_key VARCHAR PRIMARY KEY);
CREATE TABLE dim_buyer (buyer_key VARCHAR PRIMARY KEY);
CREATE TABLE dim_chamber (chamber_key INTEGER PRIMARY KEY CHECK(chamber_key BETWEEN 0 AND 4), label VARCHAR NOT NULL);
CREATE TABLE dim_market (market_key VARCHAR PRIMARY KEY, canonical_name VARCHAR NOT NULL);
CREATE TABLE dim_calendar (date DATE PRIMARY KEY, month_start DATE NOT NULL, iso_week INTEGER NOT NULL, year INTEGER NOT NULL);
CREATE TABLE fact_transaction (
 txn_key VARCHAR PRIMARY KEY, source_row_id VARCHAR UNIQUE NOT NULL REFERENCES row_audit(source_row_id),
 txn_date DATE NOT NULL REFERENCES dim_calendar(date),
 txn_type VARCHAR NOT NULL CHECK(txn_type IN ('purchase','sale')),
 farmer_key VARCHAR REFERENCES dim_farmer(farmer_key), buyer_key VARCHAR REFERENCES dim_buyer(buyer_key),
 chamber_key INTEGER NOT NULL REFERENCES dim_chamber(chamber_key),
 market_key VARCHAR NOT NULL REFERENCES dim_market(market_key), variety VARCHAR NOT NULL,
 variety_token VARCHAR, grade VARCHAR NOT NULL,
 qty_qtl DECIMAL(20,6) NOT NULL CHECK(qty_qtl > 0),
 bags_equiv DECIMAL(20,6) NOT NULL CHECK(bags_equiv > 0), ledger_bags DECIMAL(20,6),
 rate_qtl DECIMAL(20,6) NOT NULL CHECK(rate_qtl > 0),
 amount_inr DECIMAL(20,6) NOT NULL CHECK(amount_inr > 0), expected_amount_inr DECIMAL(24,6) NOT NULL,
 pay_date DATE, payment_delay_days INTEGER CHECK(payment_delay_days >= 0),
 written_off_bags INTEGER NOT NULL CHECK(written_off_bags >= 0), material_codes JSON NOT NULL,
 CHECK((txn_type = 'purchase' AND buyer_key IS NULL) OR (txn_type = 'sale' AND farmer_key IS NULL)),
 CHECK(bags_equiv = qty_qtl*2)
);
CREATE TABLE fact_market_daily (
 market_key VARCHAR NOT NULL REFERENCES dim_market(market_key), variety VARCHAR NOT NULL,
 trade_date DATE NOT NULL REFERENCES dim_calendar(date),
 price_min DECIMAL(20,6) CHECK(price_min > 0),
 price_modal DECIMAL(20,6) CHECK(price_modal > 0), price_max DECIMAL(20,6) CHECK(price_max > 0),
 arrivals_qtl DECIMAL(20,6) CHECK(arrivals_qtl >= 0), source_id VARCHAR NOT NULL,
 source_row_no INTEGER NOT NULL, source_market_id VARCHAR NOT NULL,
 source_variety VARCHAR NOT NULL, source_grade VARCHAR,
 PRIMARY KEY(market_key,variety,trade_date),
 CHECK(price_min <= price_modal), CHECK(price_modal <= price_max), CHECK(price_min <= price_max)
);

-- Explicit run-specific generic benchmarks; no inference of biological variety.
CREATE TABLE market_benchmark_mapping (
 ledger_variety VARCHAR PRIMARY KEY, source_variety VARCHAR NOT NULL,
 assumption VARCHAR NOT NULL CHECK(length(trim(assumption)) > 0)
);
