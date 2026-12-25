"""Display-only formatting. Never feeds inventory, accounting or CSV exports."""
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP, localcontext
from typing import Any


def indian_number(value: Any, places: int=2) -> str:
    """Full Indian digit grouping, including negative and missing amounts."""
    try:
        amount=Decimal(str(value))
        if not amount.is_finite():
            return '—'
        with localcontext() as context:
            context.prec=40
            amount=amount.quantize(Decimal(1).scaleb(-places),rounding=ROUND_HALF_UP)
        sign='−' if amount<0 else ''
        whole,_,fraction=f'{abs(amount):.{places}f}'.partition('.')
        tail=whole[-3:]
        leading=whole[:-3]
        groups=[]
        while leading:
            groups.insert(0,leading[-2:]);leading=leading[:-2]
        grouped=','.join(groups+[tail])
        return sign+grouped+('.'+fraction if places else '')
    except (InvalidOperation,ValueError,TypeError):
        return '—'


def rupees(value: Any,places: int=0) -> str:
    formatted=indian_number(value,places)
    if formatted=='—':
        return formatted
    return '−₹'+formatted[1:] if formatted.startswith('−') else '₹'+formatted


MONEY_COLUMNS={
    'amount','amount_inr','ledger_value','purchase_value','sale_revenue','received','due',
    'provisional_full_balance','rate_qtl','price_min','price_modal','price_max',
    'grade_reference','modal_difference','grade_difference','unallocated_revenue',
    'acquisition_basis','break_even_rate',
}


def is_money(column: str) -> bool:
    return column in MONEY_COLUMNS or column.endswith(('_cost','_profit','_rate','_value')) or column.startswith('profit_per_')


def display_frame(frame):
    """Readable table copy; raw, high-precision reports remain unchanged."""
    displayed=frame.copy()
    if list(frame.columns)==['measure','value']:
        def scenario_value(row):
            measure,value=row['measure'],row['value']
            if value is None:
                return 'Not defined'
            if is_money(measure):
                return rupees(value,2)
            unit=' kg' if measure.endswith('_kg') else ' qtl' if measure.endswith('_qtl') else ' bags' if 'bags' in measure else ' days'
            return indian_number(value,0 if measure=='holding_days' else 4)+unit
        displayed['value']=frame.apply(scenario_value,axis=1)
        displayed['measure']=frame['measure'].str.replace('_',' ').str.capitalize()
    for column in displayed.columns:
        if is_money(column):
            displayed[column]=displayed[column].map(lambda value:rupees(value,2))
        elif column.endswith('_qtl') or column in ('qty_qtl','matched_qtl'):
            displayed[column]=displayed[column].map(lambda value:indian_number(value,2))
    rate_columns={'rate_qtl','weighted_rate','actual_rate','modal_rate','grade_actual_rate',
                  'price_min','price_modal','price_max','grade_reference','modal_difference','grade_difference'}
    labels={'qty_qtl':'Quantity (qtl)','profit_per_qtl':'Profit (₹/qtl)',
            'profit_per_original_bag':'Profit (₹/original bag)'}
    displayed.columns=[labels.get(column,
        column.replace('_',' ').capitalize()+' (₹/qtl)' if column in rate_columns else
        column.replace('_qtl',' (qtl)').replace('_kg',' (kg)')
        .replace('_inr',' (₹)').replace('_',' ').capitalize()) for column in displayed.columns]
    return displayed
