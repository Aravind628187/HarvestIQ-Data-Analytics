"""Private deterministic reports and a six-page evidence-based findings brief."""
from datetime import date
from pathlib import Path
from textwrap import wrap

from .store import AnalyticsStore,Filters,csv_bytes


def generate_reports(version: Path,run_id: str,end_date: date=date(2026,11,30)) -> None:
    # Called after database close, before atomic publication. No confidential report
    # is created in the source tree or uploaded by CI.
    from reportlab.pdfgen.canvas import Canvas
    from reportlab.lib.pagesizes import A4
    store=AnalyticsStore(version)
    directory=version/'reports'
    directory.mkdir(exist_ok=True)
    stock=store.query('SELECT * FROM v_monthly_stock ORDER BY month,chamber_key,variety,grade')
    import pandas as pd
    statements=pd.concat([store.stock_statement(month.date()) for month in pd.date_range('2025-12-01','2026-11-01',freq='MS')],ignore_index=True)
    statements['prepared_by_role']='Munim'
    statements['munim_signoff_status']='Pending'
    statements['director_signoff_status']='Pending'
    buyers=store.buyer_outstanding(end_date)
    buyers['munim_signoff_status']='Pending'
    payments=store.payments(Filters(),end_date)
    for name,frame in [('monthly_stock',statements),('monthly_stock_detail',stock),('buyer_outstanding',buyers),
                       ('payment_analysis',payments),('profitability_allocations',store.allocations(Filters())),
                       ('march_september_cohort',store.allocations(Filters(),True))]:
        (directory/(name+'.csv')).write_bytes(csv_bytes(frame))
    totals=store.query('SELECT txn_type,count(*) rows,sum(qty_qtl) qtl,sum(amount_inr) value FROM fact_transaction GROUP BY 1 ORDER BY 1').to_dict('records')
    recon=store.query('SELECT disposition,count(*) rows FROM row_audit GROUP BY 1 ORDER BY 1').to_dict('records')
    coverage=store.query('SELECT match_status,count(*) rows FROM v_market_comparison GROUP BY 1 ORDER BY 1').to_dict('records')
    profit=store.profit_summary(Filters()).to_dict('records')[0]
    unmatched=store.query('SELECT count(*) rows,coalesce(sum(qty_qtl),0) qtl,coalesce(sum(unallocated_revenue),0) revenue FROM fact_unmatched_sale').to_dict('records')[0]
    losses=store.query("SELECT kind,sum(-qty_delta) loss_qtl,sum(chamber_cost) chamber_cost FROM fact_stock_movement WHERE kind IN ('STORAGE','WRITEOFF') GROUP BY 1 ORDER BY 1").to_dict('records')
    cohort=store.query('SELECT count(*) allocations,sum(qty_sold_qtl) qtl,sum(net_profit) net_profit FROM v_march_september_cohort').to_dict('records')[0]
    paid=store.query("SELECT txn_type,CASE WHEN pay_date>=txn_date AND pay_date<=? THEN 'RECORDED_PAID' ELSE 'UNKNOWN_OR_INVALID' END payment_status,count(*) rows,avg(valid_delay_days) FILTER(WHERE pay_date<=?) average_days,median(valid_delay_days) FILTER(WHERE pay_date<=?) median_days FROM v_payment_analysis GROUP BY 1,2 ORDER BY 1,2",[end_date,end_date,end_date]).to_dict('records')
    ending=store.query('SELECT sum(closing_qtl) qtl,sum(closing_bags) bags,sum(acquisition_basis) acquisition_basis,sum(carried_chamber_cost) storage_carry FROM v_monthly_stock WHERE month=?',[end_date.replace(day=1)]).to_dict('records')[0]
    def records(value):
        return '; '.join(', '.join(f'{k}={v:,.4f}' if isinstance(v,float) else f'{k}={v}' for k,v in row.items()) for row in value)
    pages=[
      ('Coverage and reliability',[
       'Scope: own-account ledger observations, December 2025 through November 2026. This is a provisional analytical model, not certified accounts.',
       'Source reconciliation (row_audit): '+records(recon),
       'Market coverage (v_market_comparison): '+records(coverage),
       'Missing market months/dates are not filled. Other/FAQ is an indicative common benchmark, not an observed ledger-variety or grade price.']),
      ('Purchases, sales and market comparison',[
       'Observed transaction totals (fact_transaction): '+records(totals),
       'Use quantity-weighted prices, and paired actual/benchmark averages on matched transactions only. Ledger amounts are preserved despite rate/quantity variances.',
       'Purchase and Direct-sale comparisons use Agra on the transaction date. Unsupported markets and missing source dates remain unmatched.',
       'The limited observed market coverage cannot establish that market conditions alone caused any loss. Storage cost, losses, acquisition basis and allocation uncertainty must also be considered.']),
      ('Inventory and lot traceability',[
       'Season-end model stock (v_monthly_stock): '+records([ending]),
       'Unmatched sale demand (fact_unmatched_sale): '+records([unmatched]),
       'FIFO matches exact known variety/grade, preferring a known same chamber, then purchase date/source ordinal. Same-day purchases precede sales; no future purchase is used.',
       'True opening stock is unknown. Zero observed opening stock is a modeling boundary, not a claim that the warehouse was empty. Fractional bag equivalents come from QTY/UNIT.']),
      ('Storage economics and profitability',[
       'Modeled realized totals including disposal events (v_profitability_events): '+records([profit]),
       'Physical losses/cost accrual (fact_stock_movement): '+records(losses),
       'Net profit = matched sale proceeds - full attributable acquisition cost - allocated chamber cost. Weight-loss and write-off costs are components of acquisition, never additional deductions.',
       'Unsold stock retains unallocated acquisition/storage basis. Fully discarded lots are separate disposal expense; unmatched sale revenue is not treated as profit.',
       'March-purchase / September-sale cohort: '+records([cohort])]),
      ('Payments and working-capital uncertainty',[
       'Recorded-date payment delays (v_payment_analysis): '+records(paid),
       f'Buyer outstanding report as of {end_date}: {len(buyers)} sale records. It reports received/due only where the ledger records a valid full-payment date by the as-of date.',
       'Missing, invalid or future payment dates do not establish a confirmed unpaid balance. A separate provisional full-balance column is labeled as an estimate. No partial receipt amount is invented.',
       'Farmer/buyer identifiers are opaque codes; no names, phone numbers, villages or free-text remarks are exported. Munim review and sign-off remain required.']),
      ('Assumptions, decisions and next steps',[
       'Calculation: 50 kg original bags; remaining-weight loss of 1% for the first four holding months, 1.5% thereafter. Partial holding months prorate days within purchase anniversaries; charges use calendar days at INR 28/bag/month.',
       'Write-offs come only from explicit ledger bag remarks. Purchase remarks affect their new lot; sale remarks consume eligible FIFO stock before that sale. Unmatched write-offs are listed, not inferred.',
       'Review unknown chambers/grades, cross-chamber fallbacks, quantity/amount variances, missing market months and the Other benchmark with the client. No profit forecast or guaranteed return is provided.',
       'Calculator and historical analytics share the storage functions. R19 weekly arrivals, rental stock, loans and ML/forecasting remain out of scope.',
       'Evidence: see versioned source/audit rows, lot allocations/movements/snapshots and CSV reports in this same private run.'])]
    markdown=['# HarvestIQ findings (six pages maximum)','',f'Run: {run_id}',f'As of: {end_date}','']
    canvas=Canvas(str(directory/'findings.pdf'),pagesize=A4,invariant=1)
    width,height=A4
    for index,(title,paragraphs) in enumerate(pages,1):
        canvas.setFillColorRGB(.06,.22,.16);canvas.setFont('Helvetica-Bold',18)
        canvas.drawString(42,height-52,title)
        y=height-90
        canvas.setFillColorRGB(.12,.16,.14);canvas.setFont('Helvetica',10)
        for paragraph in paragraphs:
            for line in wrap(paragraph,92):
                canvas.drawString(42,y,line);y-=14
            y-=14
        canvas.setFont('Helvetica',8)
        canvas.drawString(42,32,f'Confidential | HarvestIQ | {index}/6 | Run {run_id[:16]}')
        canvas.showPage()
        markdown.extend([f'## {index}. {title}','',*paragraphs,'','---',''])
    canvas.save()
    (directory/'findings.md').write_text('\n'.join(markdown)+'\n')
