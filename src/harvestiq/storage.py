"""Shared Decimal storage model for historical lots and scenario estimates.

Loss uses purchase-date monthly anniversaries. Within an anniversary interval,
linear proration is represented as a ratio of retained factors so event splitting
does not create daily compounding. Chamber cost uses calendar-day proration.
"""
from calendar import monthrange
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, localcontext

D = Decimal
ZERO = D(0)
BAG_QTL = D('0.5')
CHARGE = D(28)


def decimal(value: object) -> Decimal:
    result = D(str(value))
    if not result.is_finite():
        raise ValueError('Numeric input must be finite')
    return result


def add_months(day: date, months: int) -> date:
    index = day.year * 12 + day.month - 1 + months
    year, month = divmod(index, 12)
    return date(year, month + 1, min(day.day, monthrange(year, month + 1)[1]))


@dataclass(frozen=True)
class StorageChange:
    remaining_qtl: Decimal
    loss_qtl: Decimal
    chamber_cost: Decimal
    holding_days: int


def advance_storage(purchased: date, start: date, end: date,
                    weight_qtl: Decimal, bags: Decimal) -> StorageChange:
    """Accrue [start,end); weight/bags are the physical state at start."""
    if start < purchased or end < start or weight_qtl < 0 or bags < 0:
        raise ValueError('Invalid holding interval or physical stock')
    with localcontext() as context:
        context.prec = 34
        remaining = weight_qtl
        cursor = start
        while cursor < end and remaining > 0:
            index = max(0, (cursor.year-purchased.year)*12 + cursor.month-purchased.month)
            if add_months(purchased, index) > cursor:
                index -= 1
            left, right = add_months(purchased,index), add_months(purchased,index+1)
            until = min(right,end)
            days = D((right-left).days)
            rate = D('0.01') if index < 4 else D('0.015')
            before = 1-rate*D((cursor-left).days)/days
            after = 1-rate*D((until-left).days)/days
            remaining *= after/before
            cursor = until
        cost, cursor = ZERO, start
        while cursor < end and bags > 0:
            right = add_months(cursor.replace(day=1),1)
            until = min(right,end)
            cost += bags*CHARGE*D((until-cursor).days)/D(monthrange(cursor.year,cursor.month)[1])
            cursor = until
        return StorageChange(+remaining, +(weight_qtl-remaining), +cost, (end-start).days)


def write_off(weight_qtl: Decimal, bags: Decimal,
              requested_bags: Decimal) -> tuple[Decimal, Decimal, Decimal]:
    """Remove bags at their current mean weight; never change the shrink rate."""
    if min(weight_qtl,bags,requested_bags) < 0:
        raise ValueError('Write-off quantities must be nonnegative')
    applied = min(bags,requested_bags)
    removed = weight_qtl*applied/bags if bags else ZERO
    return weight_qtl-removed, bags-applied, removed


def scenario(purchase_date: date, sale_date: date, purchase_rate: object,
             sale_rate: object, bags: object = 1, written_off_bags: object = 0) -> dict:
    """Estimate all-stock sale; explicit write-offs occur immediately before sale.

    Calls the same functions used by the historical FIFO engine. Dates are not
    constrained to a fixed seasonal charge window. No forecast is computed.
    """
    buy, sell, count, discarded = map(decimal,(purchase_rate,sale_rate,bags,written_off_bags))
    if buy <= 0 or sell <= 0 or count <= 0 or discarded < 0 or discarded > count or sale_date < purchase_date:
        raise ValueError('Check positive prices/bags, dates and write-off limit')
    with localcontext() as context:
        context.prec = 34
        original = count*BAG_QTL
        change = advance_storage(purchase_date,purchase_date,sale_date,original,count)
        remaining, remaining_bags, discarded_weight = write_off(change.remaining_qtl,count,discarded)
        acquisition = original*buy
        revenue = remaining*sell
        gross = revenue-acquisition
        net = gross-change.chamber_cost
        return dict(holding_days=change.holding_days,original_bags=count,original_qtl=original,
                    remaining_bags=remaining_bags,remaining_qtl=remaining,remaining_kg=remaining*100,
                    weight_loss_qtl=change.loss_qtl,written_off_qtl=discarded_weight,
                    purchase_value=acquisition,sale_revenue=revenue,
                    sold_weight_cost=remaining*buy,weight_loss_value=change.loss_qtl*buy,
                    written_off_value=discarded_weight*buy,chamber_cost=change.chamber_cost,
                    gross_profit=gross,net_profit=net,profit_per_original_bag=net/count,
                    profit_per_qtl=net/remaining if remaining else None,
                    break_even_rate=(acquisition+change.chamber_cost)/remaining if remaining else None)
