"""HarvestIQ: private, local, read-only analytics. Measures live in domain/SQL."""
from datetime import date
import json
import os
from pathlib import Path

import pandas as pd
import streamlit as st

from harvestiq.presentation import display_frame,indian_number,rupees
from harvestiq.storage import scenario
from harvestiq.store import AnalyticsStore,Filters,csv_bytes,resolve_version

PAGES=(
    'Executive Overview','Data Quality and Reconciliation','Purchase and Sales Analytics',
    'Market Price Comparison','Inventory and Chamber Stock','Storage Loss and Cost Analysis',
    'Profitability Analysis','Farmer and Buyer Payment Analysis','Profit and Loss Calculator')
SEASON_MONTHS=('2025-12',)+tuple(f'2026-{month:02}' for month in range(1,12))
COLORS=['#227451','#d4a12a','#367f9a','#b05a4b']
CHAMBER_COLORS={'Unknown':'#8b9b90','Chamber 1':COLORS[0],'Chamber 2':COLORS[1],
                'Chamber 3':COLORS[2],'Chamber 4':COLORS[3]}
st.set_page_config(page_title='HarvestIQ | Trading & Storage',page_icon='🌱',layout='wide',initial_sidebar_state='auto')
st.markdown('<style>'+Path(__file__).with_name('styles.css').read_text()+'</style>',unsafe_allow_html=True)


def show_money(value,places=0):
    return rupees(value,places)


def number(value,unit=''):
    formatted=indian_number(value)
    return formatted+unit if formatted!='—' else formatted


def page_header(title,description):
    st.markdown('<div class="eyebrow">HarvestIQ · Trading &amp; storage analytics</div>',unsafe_allow_html=True)
    st.title(title)
    st.caption(description)
    st.markdown('<span class="workspace-badge">Release 1.0 · Private workspace</span>',unsafe_allow_html=True)


def chart(figure,money=False,unit=None):
    # An ordinary Streamlit heading wraps naturally at mobile widths. Keeping it
    # outside Plotly removes the title/legend collision at every chart size.
    title=figure.layout.title.text
    if title:
        st.subheader(title)
    figure.update_layout(title=None,template='plotly_white',
        font=dict(family='Arial, sans-serif',size=13,color='#254734'),
        paper_bgcolor='rgba(0,0,0,0)',plot_bgcolor='white',
        margin=dict(l=20,r=30,t=25,b=110),height=450,
        legend=dict(orientation='h',x=0,xanchor='left',y=-.25,yanchor='top',
                    title_text='',font=dict(size=12)),
        hoverlabel=dict(bgcolor='#173d2d',font_color='white'),
        separators='.,',bargap=.22)
    figure.update_xaxes(showgrid=False,automargin=True,title_standoff=18)
    figure.update_yaxes(gridcolor='#e9efeb',zerolinecolor='#ccdcd1',automargin=True,title_standoff=12)
    figure.update_traces(marker_line_width=0,selector=dict(type='bar'))
    if any(getattr(trace,'orientation',None)=='h' for trace in figure.data):
        figure.update_layout(height=max(450,max(len(trace.y) for trace in figure.data)*38+110))
    if len(figure.data)>4:
        figure.update_layout(height=540,margin=dict(b=190),legend=dict(y=-.25,maxheight=115))
    # Format monetary hover labels in Indian notation without changing plotted
    # numeric values, source precision, or downloadable data.
    if money:
        from math import ceil,floor,log10
        values=[]
        for trace in figure.data:
            if trace.y is not None:
                trace.hovertext=[rupees(v,2) for v in trace.y]
                trace.hovertemplate='%{x}<br>%{hovertext}<extra>%{fullData.name}</extra>'
                values.extend(float(v) for v in trace.y if pd.notna(v))
        if values:
            # Sum same-x bars to allow stacked monetary charts to keep readable ticks.
            positive={};negative={}
            if all(trace.type=='bar' for trace in figure.data) and figure.layout.barmode in ('relative','stack'):
                for trace in figure.data:
                    for x,y in zip(trace.x,trace.y):
                        target=positive if y>=0 else negative
                        target[str(x)]=target.get(str(x),0)+float(y)
                values+=list(positive.values())+list(negative.values())
            bars=all(trace.type=='bar' for trace in figure.data)
            low,high=(min(0,min(values)),max(0,max(values))) if bars else (min(values),max(values))
            span=high-low or 1
            magnitude=10**floor(log10(span/4))
            step=next(mult*magnitude for mult in (1,2,5,10) if mult*magnitude>=span/4)
            ticks=[i*step for i in range(floor(low/step),ceil(high/step)+1)]
            figure.update_yaxes(tickmode='array',tickvals=ticks,ticktext=[rupees(v) for v in ticks])
    elif unit:
        for trace in figure.data:
            if trace.y is not None:
                trace.hovertext=[number(v,' '+unit) for v in trace.y]
                trace.hovertemplate='%{x}<br>%{hovertext}<extra>%{fullData.name}</extra>'
    st.plotly_chart(figure,width='stretch',config={'displaylogo':False,'responsive':True,
        'scrollZoom':False,'modeBarButtonsToRemove':['lasso2d','select2d']})


def chamber_chart(frame):
    result=frame.copy()
    result['Chamber']=result.chamber_key.map(lambda value:'Unknown' if value==0 else f'Chamber {value}')
    return result


@st.cache_data(show_spinner=False,max_entries=128)
def read_query(version,sql,parameters):
    # Immutable version is part of the cache key; CURRENT is resolved on every
    # rerun. Cache lives only in local process memory, never on disk or externally.
    return AnalyticsStore(Path(version)).query(sql,list(parameters))


class DashboardStore(AnalyticsStore):
    def query(self,sql,parameters=None):
        return read_query(str(self.version),sql,tuple(parameters or ()))


def trading_volume(store,filters):
    from plotly import graph_objects as go
    frequency=st.radio('Trading volume aggregation',('Daily','Weekly','Monthly'),
        index=2,horizontal=True,key='trading_frequency',
        help='Internal ledger volumes only. Weeks start Monday. Filters apply before aggregation.')
    trading=store.trading(filters,frequency)
    if trading.empty:
        st.info('No trading records match this selection.')
        return
    figure=go.Figure()
    for index,kind in enumerate(('purchase','sale')):
        series=trading[trading.txn_type==kind]
        figure.add_trace(go.Bar(x=series.txn_date,y=series.qty_qtl,name=kind.title(),marker_color=COLORS[index]))
    figure.update_layout(barmode='group',title=f'{frequency} internal trading volume',
        xaxis_title='Period start',yaxis_title='Quantity (qtl)')
    figure.update_xaxes(tickformat='%b %Y' if frequency=='Monthly' else '%d %b')
    chart(figure,unit='qtl')
    st.caption('1 qtl = 100 kg. Weeks start Monday; boundary periods include only selected transactions. No missing periods are filled.')


def table(frame,name='report',height=360):
    if frame.empty:
        st.info('No records match this selection.')
        return
    st.dataframe(display_frame(frame),width='stretch',hide_index=True,height=height)
    st.download_button('Download sanitized CSV',csv_bytes(frame),file_name=name+'.csv',mime='text/csv',key='download_'+name)


@st.cache_data(show_spinner=False,max_entries=8)
def read_metadata(version: str):
    path=Path(version)
    return json.loads((path/'run.json').read_text()),json.loads((path/'market_provenance.json').read_text())


st.sidebar.markdown('<div class="brand"><span class="brand-mark">🌱</span><span class="brand-name">HarvestIQ</span></div>',unsafe_allow_html=True)
st.sidebar.caption('AGRICULTURAL INTELLIGENCE · RELEASE 1.0')
page=st.sidebar.radio('Workspace',PAGES,key='page')
st.sidebar.divider()
version=None;store=None
try:
    version=resolve_version(Path(os.environ.get('HARVESTIQ_OUTPUT','private/release_output')))
    with st.spinner("Loading verified dataset…"):
        metadata,provenance=read_metadata(str(version))
        store=DashboardStore(version)
except (OSError,ValueError,KeyError):
    metadata={};provenance={}

if page=='Profit and Loss Calculator':
    page_header('Storage decision calculator','Explore a scenario using the same approved storage functions as historical lots.')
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
        c[0].metric('Estimated profit / original bag',show_money(result['profit_per_original_bag'],2))
        c[1].metric('Remaining weight',number(float(result['remaining_kg']),' kg'))
        c[2].metric('Break-even sale price',show_money(result['break_even_rate'],2) if result['break_even_rate'] else 'No saleable stock')
        st.metric('Actual holding period',f"{result['holding_days']} days")
        table(pd.DataFrame([{'measure':k,'value':v} for k,v in result.items()]),'calculator_breakdown')
    except ValueError:
        st.error('Sale must be on or after purchase. Written-off bags cannot exceed original bags. Check all inputs.')
    st.stop()

if store is None:
    st.title('HarvestIQ')
    st.info('No published analytics dataset is available. Run the pipeline, then reopen this dashboard. The calculator is available without a dataset.')
    st.stop()

if page!='Executive Overview':
    import plotly.express as px

st.sidebar.subheader('Filter workspace')
st.sidebar.caption('All options selected when a filter is empty.')
start,end=date(2025,12,1),date(2026,11,30)
selection=st.sidebar.date_input('Transaction / event dates',(start,end),min_value=start,max_value=end)
if len(selection)!=2:
    st.info('Select a start and end date.');st.stop()
months=st.sidebar.multiselect('Months',SEASON_MONTHS)
chambers=st.sidebar.multiselect('Chambers',[0,1,2,3,4],format_func=lambda k:'Unknown' if k==0 else f'Chamber {k}')
varieties=st.sidebar.multiselect('Varieties',['Pukhraj','Chipsona','Bahar','Safed','Unknown'])
grades=st.sidebar.multiselect('Grades',['Gulla','Medium','Kirri','Unknown'])
filters=Filters(selection[0],selection[1],tuple(months),tuple(chambers),tuple(varieties),tuple(grades))
st.sidebar.caption('Trading: recorded chamber. Stock / profit: purchase-lot chamber. Unknown means unresolved.')
st.sidebar.caption('Private local workspace · read-only dataset')
page_header(page,'Own-account potato trading · December 2025 – November 2026')
missing=provenance.get('missing_months',
    [month for month in SEASON_MONTHS if month!=provenance['month']]
    if provenance.get('status')=='IMPORTED' and provenance.get('month') else [])
if missing:
    st.warning(f'Market coverage is incomplete: {len(missing)} monthly exports are missing. Benchmarks use reported days only.')
elif provenance.get('status')=='BLOCKED_NO_VERIFIED_DOWNLOAD':
    st.warning('Market benchmarks are unavailable: no verified market download was supplied. Missing observations are not filled.')
else:
    st.caption('Market coverage remains subject to date gaps; see the comparison page.')
st.caption('Model estimates · unknown opening stock · quantity-derived bag equivalents · indicative Other benchmark')

try:
    if page=='Executive Overview':
        overview=store.executive_summary(filters).iloc[0]
        unmatched_count,unmatched_qtl=overview.unmatched_rows,overview.unmatched_qtl
    else:
        unmatched_summary=store.unmatched_summary(filters).iloc[0]
        unmatched_count,unmatched_qtl=unmatched_summary['rows'],unmatched_summary.qty_qtl
    if unmatched_count:
        st.warning(f"Unmatched stock: {int(unmatched_count)} sale records · {number(unmatched_qtl,' qtl')}. Unmatched revenue is excluded from modeled profit; true opening stock is unknown.")
    if page=='Executive Overview':
        cards=st.columns(4)
        cards[0].metric('Purchased',number(overview.purchased_qtl,' qtl'))
        cards[1].metric('Sold in ledger',number(overview.sold_qtl,' qtl'))
        cards[2].metric('Modeled realized net',show_money(overview.net_profit))
        cards[3].metric('Allocated sold weight',number(overview.allocated_qtl,' qtl'))
        st.caption('Modeled realized net includes FIFO-matched sales and full write-off disposals. Unmatched sale revenue is excluded; unsold acquisition and storage costs remain carried.')
        trading_volume(store,filters)
        with st.expander('Coverage, model choices and run provenance'):
            st.write({'rules':metadata.get('rules_version'),'run':metadata.get('run_id'),'missing_market_months':missing})
            st.write('FIFO prefers same chamber within known variety/grade. Losses compound on remaining weight; bag costs follow actual modeled holding days. Ledger amounts are retained.')
    elif page=='Data Quality and Reconciliation':
        report=json.loads((version/'reconciliation.json').read_text())
        cards=st.columns(3)
        cards[0].metric('Source rows',indian_number(report['totals']['rows_read'],0))
        cards[1].metric('Used rows',indian_number(report['totals']['rows_used'],0))
        cards[2].metric('Excluded rows',indian_number(report['totals']['rows_excluded'],0))
        st.caption('Reconciliation covers the complete source files; transaction filters do not change source counts.')
        table(pd.DataFrame(report['files']).drop(columns=['exclusion_reasons']),'file_reconciliation')
        quality=json.loads((version/'data_quality.json').read_text())
        issues=pd.DataFrame(list(quality['used_row_material_issue_counts'].items()),columns=['reason','rows'])
        if not issues.empty:
            from textwrap import wrap
            issues['Issue']=issues.reason.map(lambda value:'<br>'.join(wrap(value.replace('_',' ').capitalize(),22)))
            chart(px.bar(issues,x='rows',y='Issue',orientation='h',color_discrete_sequence=COLORS,title='Material flags in used rows · reasons overlap',labels={'rows':'Flagged records'}))
        audit=store.query('SELECT * FROM row_audit ORDER BY source_row_id')
        with st.expander('Deidentified source-row audit'):table(audit,'row_audit')
    elif page=='Purchase and Sales Analytics':
        trading_volume(store,filters)
        table(store.trading_summary(filters),'trading_summary')
        daily=store.trading(filters)
        if not daily.empty:
            chart(px.line(daily,x='txn_date',y='weighted_rate',color='txn_type',color_discrete_sequence=COLORS,title='Quantity-weighted normalized rates · ₹/qtl',labels={'txn_type':'Transaction','weighted_rate':'Rate (₹/qtl)','txn_date':'Date'}),money=True)
            chart(px.bar(daily,x='txn_date',y='ledger_value',color='txn_type',color_discrete_sequence=COLORS,title='Recorded transaction values · ₹',labels={'txn_type':'Transaction','ledger_value':'Ledger value (₹)','txn_date':'Date'}),money=True)
        with st.expander('Deidentified transactions'):table(store.transactions(filters),'transactions')
    elif page=='Market Price Comparison':
        st.info('Other/FAQ is an indicative common benchmark. It does not establish variety or grade equivalence. Min/modal/max grade proxies are separate from mandatory modal comparisons.')
        daily=store.market_daily(filters)
        if not daily.empty:
            market=st.selectbox('Benchmark market chart',sorted(daily.benchmark_market.unique()))
            selected=daily[daily.benchmark_market==market]
            melted=selected.melt(id_vars=['txn_date','txn_type'],value_vars=['actual_rate','modal_rate','grade_actual_rate','grade_reference'],var_name='series',value_name='rate')
            melted['Reference']=melted.series.map({'actual_rate':'Ledger','modal_rate':'Modal','grade_actual_rate':'Grade ledger','grade_reference':'Grade proxy'})
            melted['Transaction']=melted.txn_type.str.title()
            figure=px.line(melted,x='txn_date',y='rate',color='Reference',line_dash='Transaction',color_discrete_sequence=COLORS,title=f'{market} · paired rates on matched observations',labels={'rate':'Rate (₹/qtl)','txn_date':'Date'})
            chart(figure,money=True)
            st.caption('Chart market selection changes this visualization only. The comparison report below retains all filtered transactions and markets.')
        comparisons=store.market(filters)
        if not comparisons.empty:
            counts=comparisons.groupby('match_status',as_index=False).size()
            counts['Coverage']=counts.match_status.str.replace('_',' ').str.capitalize()
            chart(px.bar(counts,x='Coverage',y='size',color_discrete_sequence=COLORS,title='Transaction benchmark coverage',labels={'size':'Transactions'}))
        table(comparisons,'market_comparisons')
        with st.expander('Missing reported prices / arrivals'):
            gaps=store.market_gaps(filters)
            table(gaps[gaps.missing_price|gaps.missing_arrivals],'market_gaps')
        st.caption('No weekly arrivals comparison: R19 is deferred to Release 2.0.')
    elif page=='Inventory and Chamber Stock':
        stock=store.stock(filters)
        if not stock.empty:
            chart(px.bar(chamber_chart(stock),x='as_of_date',y='closing_qtl',color='Chamber',color_discrete_map=CHAMBER_COLORS,title='Modeled month-end stock',labels={'closing_qtl':'Quantity (qtl)','as_of_date':'Month end'}),unit='qtl')
        st.caption('Snapshots are full month-end positions within the selected dates. Opening history is unavailable; unmatched sales do not create negative stock.')
        table(stock,'monthly_stock_detail')
        month=st.selectbox('Stock statement month',[date(2025,12,1)]+[date(2026,m,1) for m in range(1,12)],format_func=lambda d:d.strftime('%B %Y'))
        st.caption('Statement covers all chambers, varieties and grades for the selected month. Prepared by: Munim · Director sign-off: pending. Unknown chamber is shown separately.')
        table(store.stock_statement(month),'stock_statement')
        with st.expander('Unmatched sale quantities'):table(store.unmatched(filters),'unmatched_sales')
    elif page=='Storage Loss and Cost Analysis':
        stock=store.stock(filters)
        if not stock.empty:
            chart(px.bar(chamber_chart(stock),x='as_of_date',y='weight_loss_qtl',color='Chamber',color_discrete_map=CHAMBER_COLORS,title='Modeled storage weight loss',labels={'weight_loss_qtl':'Weight loss (qtl)','as_of_date':'Month end'}),unit='qtl')
            chart(px.bar(chamber_chart(stock),x='as_of_date',y='chamber_cost',color='Chamber',color_discrete_map=CHAMBER_COLORS,title='Accrued chamber charges',labels={'chamber_cost':'Cost (₹)','as_of_date':'Month end'}),money=True)
        st.caption('Accrued charges include unsold stock. Realized allocations appear on profitability; carried costs stay with retained stock. Write-offs reduce bags; shrink does not.')
        table(stock,'storage_monthly')
        with st.expander('Lot movements and write-off evidence'):
            table(store.movements(filters),'stock_movements')
            table(store.writeoffs(filters),'writeoff_events')
    elif page=='Profitability Analysis':
        profit=store.profit_summary(filters).iloc[0]
        c=st.columns(3)
        c[0].metric('Modeled realized net',show_money(profit.net_profit))
        c[1].metric('Net / allocated qtl',show_money(profit.profit_per_qtl,2))
        c[2].metric('Net / original bag',show_money(profit.profit_per_original_bag,2))
        st.caption('Gross = matched revenue − attributable acquisition − disposal acquisition. Net = gross − allocated/disposal chamber charges. Loss/write-off costs are parts of acquisition, not extra deductions.')
        grouped=store.profitability(filters)
        if not grouped.empty:chart(px.bar(chamber_chart(grouped),x='month',y='net_profit',color='Chamber',color_discrete_map=CHAMBER_COLORS,title='FIFO-attributed modeled net',labels={'net_profit':'Net result (₹)','month':'Month'}),money=True)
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
            figure=px.histogram(payments[payments.as_of_status=='RECORDED_PAID'],x='valid_delay_days',color='txn_type',color_discrete_sequence=COLORS,title='Days to recorded full payment',labels={'valid_delay_days':'Payment delay (days)','txn_type':'Transaction'})
            figure.update_yaxes(title_text='Recorded transactions')
            chart(figure)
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
