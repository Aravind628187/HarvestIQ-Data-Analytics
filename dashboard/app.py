"""HarvestIQ: private, local, read-only analytics. Measures live in domain/SQL."""
from datetime import date
import json
import os
from pathlib import Path
import time

import pandas as pd
from plotly import graph_objects as go
import streamlit as st

from harvestiq.storage import scenario
from harvestiq.store import AnalyticsStore,Filters,csv_bytes,resolve_version

PAGES=(
    'Executive Overview','Data Quality and Reconciliation','Purchase and Sales Analytics',
    'Market Price Comparison','Inventory and Chamber Stock','Storage Loss and Cost Analysis',
    'Profitability Analysis','Farmer and Buyer Payment Analysis','Profit and Loss Calculator')
COLORS=['#227451','#d4a12a','#367f9a','#b05a4b']
st.set_page_config(page_title='HarvestIQ | Trading & Storage',page_icon='🌱',layout='wide',initial_sidebar_state='auto')
st.markdown('''<style>
[data-testid="stAppViewContainer"]{background:#f6faf8}
[data-testid="stSidebar"]{background:#eaf2ee;border-right:1px solid #ccdfd3}
.block-container{padding-top:2rem;max-width:1450px}
[data-testid="stMetric"]{background:white;padding:1.15rem;border:1px solid #d9e7de;border-radius:14px;min-height:112px}
[data-testid="stMetricLabel"]{font-size:1rem}
h1,h2,h3{letter-spacing:-.025em;color:#173d2d}
.hero{background:#173d2d;padding:1.5rem 1.8rem;border-radius:16px;color:white;margin-bottom:1.2rem}
.hero h1{color:white;font-size:2rem;margin:0}.hero p{color:#d7e8db;margin:.5rem 0 0}
@media(max-width:600px){.block-container{padding:1rem}.hero{padding:1rem}.hero h1{font-size:1.6rem}}
</style>''',unsafe_allow_html=True)


def show_money(value):
    return '—' if value is None or pd.isna(value) else f'₹{value:,.0f}'


def number(value,unit=''):
    return '—' if value is None or pd.isna(value) else f'{value:,.2f}{unit}'


def chart(figure):
    figure.update_layout(template='plotly_white',font=dict(family='Arial',size=14,color='#16352a'),
        paper_bgcolor='rgba(0,0,0,0)',plot_bgcolor='white',margin=dict(l=10,r=10,t=45,b=10),
        legend=dict(orientation='h',y=1.16))
    st.plotly_chart(figure,width='stretch',config={'displaylogo':False,'responsive':True})


def table(frame,name='report',height=360):
    if frame.empty:
        st.info('No records match this selection.')
        return
    st.dataframe(frame,width='stretch',hide_index=True,height=height)
    st.download_button('Download sanitized CSV',csv_bytes(frame),file_name=name+'.csv',mime='text/csv',key='download_'+name)


@st.cache_data(show_spinner=False,max_entries=8)
def read_metadata(version: str):
    path=Path(version)
    return json.loads((path/'run.json').read_text()),json.loads((path/'market_provenance.json').read_text())


st.sidebar.markdown('## 🌱 HarvestIQ')
st.sidebar.caption('TRADING & STORAGE · RELEASE 1.0')
page=st.sidebar.radio('Workspace',PAGES,key='page')
st.sidebar.divider()
version=None;store=None
try:
    version=resolve_version(Path(os.environ.get('HARVESTIQ_OUTPUT','private/release_output')))
    with st.spinner("Loading verified dataset…"):
        metadata,provenance=read_metadata(str(version))
        store=AnalyticsStore(version)
except (OSError,ValueError,KeyError):
    metadata={};provenance={}

if page=='Profit and Loss Calculator':
    st.markdown('<div class="hero"><h1>Storage decision calculator</h1><p>Explore an estimate using the same loss and cost model as historical lots.</p></div>',unsafe_allow_html=True)
    st.caption('Scenario inputs are independent of the transaction filters. This is an estimate, not a guaranteed profit or a price forecast.')
    left,right=st.columns(2)
    with left:
        purchase=st.date_input('Purchase date',date(2026,3,1),key='calc_purchase')
        buy=st.number_input('Purchase price · ₹/quintal',min_value=0.01,value=800.0,step=10.0)
        bags=st.number_input('Original 50 kg bags',min_value=1.0,value=1.0,step=1.0)
    with right:
        sale=st.date_input('Sale date',date(2026,9,1),key='calc_sale')
        sell=st.number_input('Expected sale price · ₹/quintal',min_value=0.01,value=1200.0,step=10.0)
        writeoff=st.number_input('Assumed written-off bags',min_value=0.0,value=0.0,step=1.0)
    st.caption('Write-offs occur immediately before sale in this scenario. Monthly anniversaries govern loss; calendar-day fractions govern chamber charges. Bag count falls only for actual withdrawals/write-offs.')
    try:
        result=scenario(purchase,sale,buy,sell,bags,writeoff)
        c=st.columns(3)
        c[0].metric('Estimated profit / original bag',show_money(float(result['profit_per_original_bag'])))
        c[1].metric('Remaining weight',number(float(result['remaining_kg']),' kg'))
        c[2].metric('Break-even sale price',show_money(float(result['break_even_rate'])) if result['break_even_rate'] else 'No saleable stock')
        st.metric('Actual holding days',result['holding_days'])
        table(pd.DataFrame([{'measure':k,'value':str(v) if v is not None else 'Not defined'} for k,v in result.items()]),'calculator_breakdown')
    except ValueError:
        st.error('Sale must be on or after purchase. Written-off bags cannot exceed original bags. Check all inputs.')
    st.stop()

if store is None:
    st.title('HarvestIQ')
    st.info('No published analytics dataset is available. Run the pipeline, then reopen this dashboard. The calculator is available without a dataset.')
    st.stop()

if page!='Executive Overview':
    import plotly.express as px

start,end=date(2025,12,1),date(2026,11,30)
selection=st.sidebar.date_input('Transaction / event dates',(start,end),min_value=start,max_value=end)
if len(selection)!=2:
    st.info('Select a start and end date.');st.stop()
months=st.sidebar.multiselect('Months',[f'{y}-{m:02}' for y,m in [(2025,12)]+[(2026,m) for m in range(1,12)]])
chambers=st.sidebar.multiselect('Chambers',[0,1,2,3,4],format_func=lambda k:'Unknown' if k==0 else f'Chamber {k}')
varieties=st.sidebar.multiselect('Varieties',['Pukhraj','Chipsona','Bahar','Safed','Unknown'])
grades=st.sidebar.multiselect('Grades',['Gulla','Medium','Kirri','Unknown'])
filters=Filters(selection[0],selection[1],tuple(months),tuple(chambers),tuple(varieties),tuple(grades))
st.sidebar.caption('Trading: recorded chamber. Stock / profit: purchase-lot chamber. Unknown means unresolved.')
st.sidebar.caption('Private local workspace · read-only dataset')
st.markdown('<div class="hero"><h1>HarvestIQ</h1><p>Own-account potato trading, stock and storage economics.</p></div>',unsafe_allow_html=True)
st.title(page)
missing=provenance.get('missing_months',[])
if missing:
    st.warning(f'Market coverage is incomplete: {len(missing)} monthly exports are missing. Benchmarks use reported days only.')
else:
    st.caption('Market coverage remains subject to date gaps; see the comparison page.')
st.caption('Model estimates · unknown opening stock · quantity-derived bag equivalents · indicative Other benchmark')

try:
    if page=='Executive Overview':
        summary=store.trading_summary(filters)
        profit=store.profit_summary(filters).iloc[0]
        bought=summary[summary.txn_type=='purchase'];sold=summary[summary.txn_type=='sale']
        cards=st.columns(4)
        cards[0].metric('Purchased',number(bought.qty_qtl.sum(),' qtl'))
        cards[1].metric('Sold in ledger',number(sold.qty_qtl.sum(),' qtl'))
        cards[2].metric('Modeled realized net',show_money(profit.net_profit))
        cards[3].metric('Allocated sold weight',number(profit.qty_qtl,' qtl'))
        st.caption('Modeled realized net includes FIFO-matched sales and full write-off disposals. Unmatched sale revenue is excluded; unsold acquisition and storage costs remain carried.')
        trading=store.trading(filters)
        if not trading.empty:
            figure=go.Figure()
            for index,kind in enumerate(('purchase','sale')):
                series=trading[trading.txn_type==kind]
                figure.add_trace(go.Bar(x=series.txn_date,y=series.qty_qtl,name=kind,marker_color=COLORS[index]))
            figure.update_layout(barmode='group',title='Observed trading volumes · quintals')
            chart(figure)
        unmatched=store.unmatched(filters)
        st.info(f'{len(unmatched)} sale records have unmatched quantities in this selection. True opening stock is unknown.')
        with st.expander('Coverage, model choices and run provenance'):
            st.write({'rules':metadata.get('rules_version'),'run':metadata.get('run_id'),'missing_market_months':missing})
            st.write('FIFO prefers same chamber within known variety/grade. Losses compound on remaining weight; bag costs follow actual modeled holding days. Ledger amounts are retained.')
    elif page=='Data Quality and Reconciliation':
        report=json.loads((version/'reconciliation.json').read_text())
        cards=st.columns(3)
        cards[0].metric('Source rows',report['totals']['rows_read'])
        cards[1].metric('Used rows',report['totals']['rows_used'])
        cards[2].metric('Excluded rows',report['totals']['rows_excluded'])
        st.caption('Reconciliation covers the complete source files; transaction filters do not change source counts.')
        table(pd.DataFrame(report['files']).drop(columns=['exclusion_reasons']),'file_reconciliation')
        quality=json.loads((version/'data_quality.json').read_text())
        issues=pd.DataFrame(list(quality['used_row_material_issue_counts'].items()),columns=['reason','rows'])
        if not issues.empty:chart(px.bar(issues,x='rows',y='reason',orientation='h',color_discrete_sequence=COLORS,title='Material flags in used rows · reasons overlap'))
        audit=store.query('SELECT * FROM row_audit ORDER BY source_row_id')
        with st.expander('Deidentified source-row audit'):table(audit,'row_audit')
    elif page=='Purchase and Sales Analytics':
        table(store.trading_summary(filters),'trading_summary')
        daily=store.trading(filters)
        if not daily.empty:
            chart(px.line(daily,x='txn_date',y='weighted_rate',color='txn_type',color_discrete_sequence=COLORS,title='Quantity-weighted normalized rates · ₹/qtl'))
            chart(px.bar(daily,x='txn_date',y='ledger_value',color='txn_type',color_discrete_sequence=COLORS,title='Recorded transaction values · ₹'))
        with st.expander('Deidentified transactions'):table(store.transactions(filters),'transactions')
    elif page=='Market Price Comparison':
        st.info('Other/FAQ is an indicative common benchmark. It does not establish variety or grade equivalence. Min/modal/max grade proxies are separate from mandatory modal comparisons.')
        daily=store.market_daily(filters)
        if not daily.empty:
            melted=daily.melt(id_vars=['txn_date','txn_type','benchmark_market'],value_vars=['actual_rate','modal_rate','grade_actual_rate','grade_reference'],var_name='series',value_name='rate')
            chart(px.line(melted,x='txn_date',y='rate',color='series',line_dash='txn_type',facet_row='benchmark_market',color_discrete_sequence=COLORS,title='Paired rates on matched observations only · ₹/qtl'))
        comparisons=store.market(filters)
        if not comparisons.empty:
            counts=comparisons.groupby('match_status',as_index=False).size()
            chart(px.bar(counts,x='match_status',y='size',color_discrete_sequence=COLORS,title='Transaction benchmark coverage'))
        table(comparisons,'market_comparisons')
        with st.expander('Missing reported prices / arrivals'):
            gaps=store.market_gaps(filters)
            table(gaps[gaps.missing_price|gaps.missing_arrivals],'market_gaps')
        st.caption('No weekly arrivals comparison: R19 is deferred to Release 2.0.')
    elif page=='Inventory and Chamber Stock':
        stock=store.stock(filters)
        if not stock.empty:
            chart(px.bar(stock,x='as_of_date',y='closing_qtl',color='chamber_key',color_discrete_sequence=COLORS,title='Modeled month-end stock · quintals'))
        st.caption('Snapshots are full month-end positions within the selected dates. Opening history is unavailable; unmatched sales do not create negative stock.')
        table(stock,'monthly_stock_detail')
        month=st.selectbox('Stock statement month',[date(2025,12,1)]+[date(2026,m,1) for m in range(1,12)],format_func=lambda d:d.strftime('%B %Y'))
        st.caption('Statement covers all chambers, varieties and grades for the selected month. Prepared by: Munim · Director sign-off: pending. Unknown chamber is shown separately.')
        table(store.stock_statement(month),'stock_statement')
        with st.expander('Unmatched sale quantities'):table(store.unmatched(filters),'unmatched_sales')
    elif page=='Storage Loss and Cost Analysis':
        stock=store.stock(filters)
        if not stock.empty:
            chart(px.bar(stock,x='as_of_date',y='weight_loss_qtl',color='chamber_key',color_discrete_sequence=COLORS,title='Modeled weight loss · quintals'))
            chart(px.bar(stock,x='as_of_date',y='chamber_cost',color='chamber_key',color_discrete_sequence=COLORS,title='Accrued chamber charges · ₹'))
        st.caption('Accrued charges include unsold stock. Realized allocations appear on profitability; carried costs stay with retained stock. Write-offs reduce bags; shrink does not.')
        table(stock,'storage_monthly')
        with st.expander('Lot movements and write-off evidence'):
            table(store.movements(filters),'stock_movements')
            table(store.writeoffs(filters),'writeoff_events')
    elif page=='Profitability Analysis':
        profit=store.profit_summary(filters).iloc[0]
        c=st.columns(3)
        c[0].metric('Modeled realized net',show_money(profit.net_profit))
        c[1].metric('Net / allocated qtl',show_money(profit.profit_per_qtl))
        c[2].metric('Net / original bag',show_money(profit.profit_per_original_bag))
        st.caption('Gross = matched revenue − attributable acquisition − disposal acquisition. Net = gross − allocated/disposal chamber charges. Loss/write-off costs are parts of acquisition, not extra deductions.')
        grouped=store.profitability(filters)
        if not grouped.empty:chart(px.bar(grouped,x='month',y='net_profit',color='chamber_key',color_discrete_sequence=COLORS,title='FIFO-attributed modeled net · ₹'))
        table(grouped,'profitability_summary')
        with st.expander('Complete lot-level calculation breakdown'):table(store.allocations(filters),'lot_profitability')
        st.subheader('March purchase → September sale cohort')
        table(store.allocations(filters,True),'march_september_cohort')
        with st.expander('Disposals and retained basis'):
            table(store.disposals(filters),'disposals')
            st.caption('Fully written-off lot costs are disposal expense. They are not subtracted again from another lot’s sale margin. Unmatched sale revenue has no modeled cost basis.')
    elif page=='Farmer and Buyer Payment Analysis':
        as_of=st.date_input('Payment report as of',filters.end,key='payment_as_of')
        payments=store.payments(filters,as_of)
        st.info('A valid full-payment date is a ledger-recorded paid proxy, subject to Munim confirmation. Missing/invalid/future dates mean unknown status. Partial receipts are unavailable.')
        if not payments.empty:
            chart(px.histogram(payments[payments.as_of_status=='RECORDED_PAID'],x='valid_delay_days',color='txn_type',color_discrete_sequence=COLORS,title='Days to recorded full payment'))
        table(payments,'payment_analysis')
        st.subheader('Buyers outstanding · supplied report format')
        st.caption('Received is the full ledger amount only with a valid payment by the as-of date. Due is unknown otherwise; provisional full balance is separate. Munim sign-off: pending.')
        table(store.buyer_outstanding(as_of,filters),'buyer_outstanding')
    with st.expander('Private findings and downloadable report pack'):
        st.caption('These downloads remain confidential. No personal names, mobile numbers or villages are included.')
        for filename,label in [('findings.pdf','Download findings PDF · six pages'),('monthly_stock.csv','Download full monthly stock report'),('buyer_outstanding.csv','Download full buyer outstanding report')]:
            path=version/'reports'/filename
            if path.exists():st.download_button(label,path.read_bytes(),file_name=filename,key='pack_'+filename)
except Exception:
    # Never render raw DB exceptions, SQL arguments or source values in the UI.
    st.error('This view could not be loaded. Check that the current dataset was built with the Release 1.0 pipeline, then retry.')
