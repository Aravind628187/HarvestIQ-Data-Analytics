-- Model outputs use controlled decimal precision; all source identifiers are opaque.
CREATE TABLE fact_lot (
 lot_id VARCHAR PRIMARY KEY REFERENCES fact_transaction(txn_key),
 purchase_source_row_id VARCHAR NOT NULL REFERENCES row_audit(source_row_id),
 purchase_date DATE NOT NULL, chamber_key INTEGER NOT NULL REFERENCES dim_chamber(chamber_key),
 variety VARCHAR NOT NULL, grade VARCHAR NOT NULL,
 original_qtl DECIMAL(24,10) NOT NULL CHECK(original_qtl>0),
 original_bags DECIMAL(24,10) NOT NULL CHECK(original_bags>0),
 purchase_value DECIMAL(28,10) NOT NULL CHECK(purchase_value>0)
);
CREATE TABLE fact_lot_allocation (
 allocation_id VARCHAR PRIMARY KEY, lot_id VARCHAR NOT NULL REFERENCES fact_lot(lot_id),
 sale_txn_key VARCHAR NOT NULL REFERENCES fact_transaction(txn_key),
 sale_source_row_id VARCHAR NOT NULL REFERENCES row_audit(source_row_id), sale_date DATE NOT NULL,
 qty_sold_qtl DECIMAL(24,10) NOT NULL CHECK(qty_sold_qtl>0), bags_sold DECIMAL(24,10) NOT NULL,
 allocated_buy_qtl DECIMAL(24,10) NOT NULL, allocated_weight_loss_qtl DECIMAL(24,10) NOT NULL,
 allocated_writeoff_qtl DECIMAL(24,10) NOT NULL, original_bags DECIMAL(24,10) NOT NULL,
 sold_weight_cost DECIMAL(28,10) NOT NULL, weight_loss_cost DECIMAL(28,10) NOT NULL,
 writeoff_cost DECIMAL(28,10) NOT NULL, acquisition_cost DECIMAL(28,10) NOT NULL,
 chamber_cost DECIMAL(28,10) NOT NULL, sale_revenue DECIMAL(28,10) NOT NULL,
 gross_profit DECIMAL(28,10) NOT NULL, net_profit DECIMAL(28,10) NOT NULL,
 holding_days INTEGER NOT NULL CHECK(holding_days>=0), assumption_codes JSON NOT NULL
);
CREATE TABLE fact_stock_movement (
 movement_id VARCHAR PRIMARY KEY, lot_id VARCHAR NOT NULL REFERENCES fact_lot(lot_id),
 event_date DATE NOT NULL, kind VARCHAR NOT NULL CHECK(kind IN ('PURCHASE','SALE','WRITEOFF','STORAGE')),
 qty_delta DECIMAL(24,10) NOT NULL, bags_delta DECIMAL(24,10) NOT NULL,
 chamber_cost DECIMAL(28,10) NOT NULL CHECK(chamber_cost>=0),
 source_row_id VARCHAR REFERENCES row_audit(source_row_id)
);
CREATE TABLE fact_lot_snapshot (
 lot_id VARCHAR NOT NULL REFERENCES fact_lot(lot_id), month DATE NOT NULL, as_of_date DATE NOT NULL,
 qty_qtl DECIMAL(24,10) NOT NULL CHECK(qty_qtl>=0), bags DECIMAL(24,10) NOT NULL CHECK(bags>=0),
 acquisition_basis DECIMAL(28,10) NOT NULL CHECK(acquisition_basis>=0),
 saleable_cost DECIMAL(28,10) NOT NULL, loss_cost DECIMAL(28,10) NOT NULL,
 writeoff_cost DECIMAL(28,10) NOT NULL, chamber_cost DECIMAL(28,10) NOT NULL,
 PRIMARY KEY(lot_id,month)
);
CREATE TABLE fact_unmatched_sale (
 sale_txn_key VARCHAR PRIMARY KEY REFERENCES fact_transaction(txn_key),
 source_row_id VARCHAR NOT NULL REFERENCES row_audit(source_row_id), sale_date DATE NOT NULL,
 qty_qtl DECIMAL(24,10) NOT NULL CHECK(qty_qtl>0),
 unallocated_revenue DECIMAL(28,10) NOT NULL, reason VARCHAR NOT NULL
);
CREATE TABLE fact_writeoff_event (
 source_row_id VARCHAR PRIMARY KEY REFERENCES row_audit(source_row_id), event_date DATE NOT NULL,
 requested_bags DECIMAL(24,10) NOT NULL, applied_bags DECIMAL(24,10) NOT NULL,
 unmatched_bags DECIMAL(24,10) NOT NULL CHECK(unmatched_bags>=0), reason VARCHAR NOT NULL,
 CHECK(abs(requested_bags-applied_bags-unmatched_bags)<0.00001)
);
CREATE TABLE fact_disposal (
 disposal_id VARCHAR PRIMARY KEY, lot_id VARCHAR NOT NULL REFERENCES fact_lot(lot_id),
 event_date DATE NOT NULL, source_row_id VARCHAR NOT NULL REFERENCES row_audit(source_row_id),
 acquisition_cost DECIMAL(28,10) NOT NULL, chamber_cost DECIMAL(28,10) NOT NULL,
 loss_cost DECIMAL(28,10) NOT NULL, writeoff_cost DECIMAL(28,10) NOT NULL,
 original_bags DECIMAL(24,10) NOT NULL
);
