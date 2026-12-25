"""Deterministic, traceable FIFO with explicit unmatched demand and loss costs.

No opening history is fabricated. Physical bags are quantity-derived equivalents.
Same known chamber is preferred within exact known variety/grade. No future lot
is eligible. Costs of physical loss remain allocated once to sale/retained stock;
fully written-off lots become disposal expense instead of negative inventory.
"""
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal, localcontext
import json

from .storage import BAG_QTL, ZERO, add_months, advance_storage, decimal, write_off

EPSILON = Decimal('0.00000001')


@dataclass
class Lot:
    key: str
    source: str
    purchased: date
    chamber: int
    variety: str
    grade: str
    weight: Decimal
    bags: Decimal
    saleable_cost: Decimal
    original_qty: Decimal
    original_bags: Decimal
    acquisition: Decimal
    last: date
    loss_cost: Decimal = ZERO
    writeoff_cost: Decimal = ZERO
    storage_cost: Decimal = ZERO
    loss_qty: Decimal = ZERO
    writeoff_qty: Decimal = ZERO
    original_bags_basis: Decimal = ZERO

    @property
    def basis(self) -> Decimal:
        return self.saleable_cost+self.loss_cost+self.writeoff_cost


def source_order(value: str) -> tuple[str,int,str]:
    prefix,_,ordinal=value.rpartition(':')
    return (prefix,int(ordinal) if ordinal.isdigit() else 0,value)


def allocate(transactions: list[dict], end_date: date) -> dict[str,list[dict]]:
    """Return native Decimal records; SQL enforces final types and invariants."""
    with localcontext() as context:
        context.prec = 34
        return _allocate(transactions,end_date)


def _allocate(transactions: list[dict], end_date: date) -> dict[str,list[dict]]:
    lots: list[Lot] = []
    active: dict[tuple[str,str],list[Lot]] = defaultdict(list)
    movements: list[dict] = []
    allocations: list[dict] = []
    snapshots: list[dict] = []
    unmatched: list[dict] = []
    writeoffs: list[dict] = []
    disposals: list[dict] = []
    accrual: dict[tuple[str,date],dict] = {}
    by_day: dict[date,list[dict]] = defaultdict(list)
    for row in transactions:
        if row['txn_date'] <= end_date:
            by_day[row['txn_date']].append(row)
    if not by_day:
        return {name:[] for name in ('fact_lot','fact_lot_allocation','fact_stock_movement',
            'fact_lot_snapshot','fact_unmatched_sale','fact_writeoff_event','fact_disposal')}
    first = min(by_day).replace(day=1)
    end_exclusive = end_date+timedelta(days=1)
    boundaries=[]
    boundary=add_months(first,1)
    while boundary <= end_exclusive:
        boundaries.append(boundary)
        boundary=add_months(boundary,1)
    dates=sorted(set(by_day)|set(boundaries)|{end_exclusive})

    def movement(lot: Lot, day: date, kind: str, weight: Decimal, bags: Decimal,
                 source: str | None, cost: Decimal = ZERO) -> None:
        movements.append(dict(movement_id=f'm{len(movements):09}',lot_id=lot.key,
            event_date=day,kind=kind,qty_delta=weight,bags_delta=bags,
            chamber_cost=cost,source_row_id=source))

    def eligible(txn: dict) -> list[Lot]:
        if 'Unknown' in (txn['variety'],txn['grade']):
            return []
        candidates=[lot for lot in active[(txn['variety'],txn['grade'])]
                    if lot.purchased <= txn['txn_date'] and lot.weight > EPSILON]
        return sorted(candidates,key=lambda lot:(
            0 if txn['chamber_key'] and lot.chamber==txn['chamber_key'] else 1,
            lot.purchased,source_order(lot.source)))

    def remove_writeoff(lot: Lot, count: Decimal, day: date, source: str) -> Decimal:
        applied=min(count,lot.bags)
        if not applied:
            return ZERO
        old=lot.weight
        weight,bags,removed=write_off(old,lot.bags,applied)
        cost=lot.saleable_cost*removed/old
        lot.saleable_cost-=cost
        lot.writeoff_cost+=cost
        lot.writeoff_qty+=removed
        lot.weight,lot.bags=weight,bags
        movement(lot,day,'WRITEOFF',-removed,-applied,source)
        if lot.weight <= EPSILON:
            disposals.append(dict(disposal_id=f'd{len(disposals):09}',lot_id=lot.key,
                event_date=day,source_row_id=source,acquisition_cost=lot.basis,
                chamber_cost=lot.storage_cost,loss_cost=lot.loss_cost,writeoff_cost=lot.writeoff_cost,
                original_bags=lot.original_bags_basis))
            lot.weight=lot.bags=lot.saleable_cost=lot.loss_cost=lot.writeoff_cost=ZERO
            lot.storage_cost=lot.loss_qty=lot.writeoff_qty=lot.original_bags_basis=ZERO
        return applied

    for day in dates:
        # Accrue before event-day purchases/withdrawals (start inclusive, end exclusive).
        for lot in lots:
            if lot.weight > EPSILON and day > lot.last:
                change=advance_storage(lot.purchased,lot.last,day,lot.weight,lot.bags)
                loss_value=lot.saleable_cost*change.loss_qtl/lot.weight
                lot.saleable_cost-=loss_value
                lot.loss_cost+=loss_value
                lot.loss_qty+=change.loss_qtl
                lot.storage_cost+=change.chamber_cost
                # Boundaries ensure each segment is inside exactly one calendar month.
                month=lot.last.replace(day=1)
                key=(lot.key,month)
                if key not in accrual:
                    accrual[key]=dict(lot=lot,month=month,qty=ZERO,cost=ZERO)
                accrual[key]['qty']+=change.loss_qtl
                accrual[key]['cost']+=change.chamber_cost
                lot.weight=change.remaining_qtl
            lot.last=day
        if day in boundaries or day==end_exclusive:
            month=(day-timedelta(days=1)).replace(day=1)
            for lot in lots:
                snapshots.append(dict(lot_id=lot.key,month=month,as_of_date=day-timedelta(days=1),
                    qty_qtl=lot.weight,bags=lot.bags,acquisition_basis=lot.basis,
                    saleable_cost=lot.saleable_cost,loss_cost=lot.loss_cost,
                    writeoff_cost=lot.writeoff_cost,chamber_cost=lot.storage_cost))
        if day==end_exclusive:
            continue
        events=sorted(by_day.get(day,[]),key=lambda r:(r['txn_type']!='purchase',source_order(r['source_row_id'])))
        for txn in events:
            qty=decimal(txn['qty_qtl']);amount=decimal(txn['amount_inr'])
            own=None
            if txn['txn_type']=='purchase':
                own=Lot(txn['txn_key'],txn['source_row_id'],day,txn['chamber_key'],txn['variety'],
                    txn['grade'],qty,qty/BAG_QTL,amount,qty,qty/BAG_QTL,amount,day,
                    original_bags_basis=qty/BAG_QTL)
                lots.append(own);active[(own.variety,own.grade)].append(own)
                movement(own,day,'PURCHASE',qty,own.bags,own.source)
            requested=decimal(txn['written_off_bags'])
            remaining=requested
            for lot in ([own] if own else eligible(txn)):
                if remaining <= ZERO:
                    break
                remaining-=remove_writeoff(lot,remaining,day,txn['source_row_id'])
            if requested:
                writeoffs.append(dict(source_row_id=txn['source_row_id'],event_date=day,
                    requested_bags=requested,applied_bags=requested-remaining,unmatched_bags=remaining,
                    reason='MATCHED' if remaining==0 else 'NO_ELIGIBLE_STOCK'))
            if own:
                continue
            needed=qty
            for lot in eligible(txn):
                if needed <= EPSILON:
                    break
                sold=min(needed,lot.weight)
                fraction=sold/lot.weight
                bags=lot.bags*fraction
                sold_cost=lot.saleable_cost*fraction
                loss=lot.loss_cost*fraction
                written=lot.writeoff_cost*fraction
                charge=lot.storage_cost*fraction
                consumed=sold+lot.loss_qty*fraction+lot.writeoff_qty*fraction
                original_bags=lot.original_bags_basis*fraction
                flags=['BAG_EQUIVALENTS_FROM_QTY','UNKNOWN_OPENING_STOCK']
                if not txn['chamber_key'] or not lot.chamber:
                    flags.append('UNKNOWN_CHAMBER_ALLOCATION')
                elif txn['chamber_key']!=lot.chamber:
                    flags.append('CROSS_CHAMBER_FALLBACK')
                revenue=amount*sold/qty
                gross=revenue-sold_cost-loss-written
                allocations.append(dict(allocation_id=f'a{len(allocations):09}',lot_id=lot.key,
                    sale_txn_key=txn['txn_key'],sale_source_row_id=txn['source_row_id'],sale_date=day,
                    qty_sold_qtl=sold,bags_sold=bags,allocated_buy_qtl=consumed,
                    allocated_weight_loss_qtl=lot.loss_qty*fraction,allocated_writeoff_qtl=lot.writeoff_qty*fraction,
                    original_bags=original_bags,sold_weight_cost=sold_cost,weight_loss_cost=loss,
                    writeoff_cost=written,acquisition_cost=sold_cost+loss+written,
                    chamber_cost=charge,sale_revenue=revenue,gross_profit=gross,net_profit=gross-charge,
                    holding_days=(day-lot.purchased).days,assumption_codes=json.dumps(flags)))
                movement(lot,day,'SALE',-sold,-bags,txn['source_row_id'])
                lot.weight-=sold;lot.bags-=bags
                for field in ('saleable_cost','loss_cost','writeoff_cost','storage_cost','loss_qty','writeoff_qty','original_bags_basis'):
                    setattr(lot,field,getattr(lot,field)*(1-fraction))
                needed-=sold
            if needed > EPSILON:
                unmatched.append(dict(sale_txn_key=txn['txn_key'],source_row_id=txn['source_row_id'],
                    sale_date=day,qty_qtl=needed,unallocated_revenue=amount*needed/qty,
                    reason='UNKNOWN_VARIETY_OR_GRADE' if 'Unknown' in (txn['variety'],txn['grade']) else 'INSUFFICIENT_OBSERVED_STOCK'))
    for (key,month),entry in sorted(accrual.items()):
        movement(entry['lot'],min(add_months(month,1),end_exclusive)-timedelta(days=1),
                 'STORAGE',-entry['qty'],ZERO,None,entry['cost'])
    # Native precision conservation before database casts.
    for lot in lots:
        related=[r for r in movements if r['lot_id']==lot.key]
        if abs(sum((r['qty_delta'] for r in related),ZERO)-lot.weight)>EPSILON:
            raise ValueError('Lot weight conservation failed')
        allocated=sum((r['acquisition_cost'] for r in allocations if r['lot_id']==lot.key),ZERO)
        disposed=sum((r['acquisition_cost'] for r in disposals if r['lot_id']==lot.key),ZERO)
        if abs(allocated+disposed+lot.basis-lot.acquisition)>EPSILON:
            raise ValueError('Lot acquisition conservation failed')
    return dict(fact_lot=[dict(lot_id=l.key,purchase_source_row_id=l.source,purchase_date=l.purchased,
        chamber_key=l.chamber,variety=l.variety,grade=l.grade,original_qtl=l.original_qty,
        original_bags=l.original_bags,purchase_value=l.acquisition) for l in lots],
        fact_lot_allocation=allocations,fact_stock_movement=movements,
        fact_lot_snapshot=snapshots,fact_unmatched_sale=unmatched,
        fact_writeoff_event=writeoffs,fact_disposal=disposals)
