"""Local browser QA; optional confidential screenshots stay under private/.

Run after publishing a private dataset. Chrome must already be installed.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import time
from urllib.request import urlopen

from playwright.sync_api import sync_playwright


PAGES = (
    'Executive Overview', 'Data Quality and Reconciliation',
    'Purchase and Sales Analytics', 'Market Price Comparison',
    'Inventory and Chamber Stock', 'Storage Loss and Cost Analysis',
    'Profitability Analysis', 'Farmer and Buyer Payment Analysis',
    'Profit and Loss Calculator',
)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=Path('private/release_output'))
    parser.add_argument('--port', type=int, default=8517)
    parser.add_argument('--screenshots',action='store_true',help='Save private desktop/mobile review images; never commit them')
    parser.add_argument('--startup-only',action='store_true',help='Measure startup without repeating the page review')
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    from harvestiq.store import resolve_version
    version = resolve_version(args.output)
    run_id = json.loads((version/'run.json').read_text())['run_id']
    env = {**os.environ, 'HARVESTIQ_OUTPUT': str(args.output.resolve())}
    url = f'http://127.0.0.1:{args.port}'
    # Refuse to accidentally inspect another process already on this port.
    try:
        with urlopen(url+'/_stcore/health', timeout=.2):
            raise RuntimeError('QA port is already in use; select another port')
    except OSError:
        pass
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel='chrome', headless=True)
        started = time.perf_counter()
        server = subprocess.Popen(
            [sys.executable, '-m', 'streamlit', 'run', str(root/'dashboard/app.py'),
             '--server.address', '127.0.0.1', '--server.port', str(args.port)],
            cwd=root, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            for _ in range(150):
                if server.poll() is not None:
                    raise RuntimeError('Dashboard server failed to start')
                try:
                    with urlopen(url+'/_stcore/health', timeout=.2):
                        break
                except OSError:
                    time.sleep(.1)
            else:
                raise RuntimeError('Dashboard server readiness timed out')
            ready = time.perf_counter()-started
            page_started=time.perf_counter()
            page = browser.new_page(viewport={'width': 1440, 'height': 1000})
            page_setup=time.perf_counter()-page_started
            page.goto(url)
            document_ready=time.perf_counter()-started
            page.get_by_text('Allocated sold weight', exact=True).wait_for(timeout=30000)
            first_render = time.perf_counter()-started
            page.locator('[data-testid="stApp"][data-test-script-state="notRunning"]').wait_for(timeout=30000)
            page.locator('[data-testid="stPlotlyChart"] .main-svg').first.wait_for(timeout=30000)
            first_view = time.perf_counter()-started
            statuses = {}
            visual_directory=root/'private/dashboard_visual_qa'
            if args.screenshots:
                visual_directory.mkdir(parents=True,exist_ok=True)
            for index,name in enumerate(() if args.startup_only else PAGES,1):
                page.set_viewport_size({'width':1440,'height':1000})
                page.locator('[data-testid="stSidebar"]').get_by_text(name, exact=True).click()
                heading = 'Storage decision calculator' if name==PAGES[-1] else name
                page.get_by_role('heading', name=heading, exact=True).wait_for(timeout=30000)
                # Wait for the Streamlit script to finish, not only its heading.
                page.locator('[data-testid="stApp"][data-test-script-state="notRunning"]').wait_for(timeout=30000)
                if page.locator('[data-testid="stException"]').count():
                    raise RuntimeError('A dashboard page raised an exception')
                if page.get_by_text('This view could not be loaded.', exact=False).count():
                    raise RuntimeError('A dashboard page failed to load')
                checks={}
                for width,label in ((1440,'desktop'),(390,'mobile')):
                    page.set_viewport_size({'width':width,'height':1000 if width==1440 else 844})
                    # Plotly's responsive resize is asynchronous.
                    page.wait_for_timeout(400)
                    overflow = page.evaluate('Math.max(0,document.documentElement.scrollWidth-innerWidth)')
                    clipped = page.locator('[data-testid="stMetricValue"]').evaluate_all('nodes => nodes.some(n => n.scrollWidth>n.clientWidth+1 || n.scrollHeight>n.clientHeight+1)')
                    if overflow or clipped:
                        raise RuntimeError('Dashboard overflow or clipped metric detected')
                    checks[label]=dict(horizontal_overflow_px=overflow,clipped_metrics=clipped)
                    if args.screenshots:
                        # Streamlit scrolls inside stMain; document full-page
                        # screenshots leave blank regions below the viewport.
                        page.locator('[data-testid="stMain"]').evaluate('(node)=>node.scrollTop=0')
                        page.screenshot(path=str(visual_directory/f'{index:02}-{label}.png'))
                        charts=page.locator('[data-testid="stPlotlyChart"]')
                        for chart_index in range(charts.count()):
                            plot=charts.nth(chart_index)
                            plot.scroll_into_view_if_needed()
                            plot.locator('.main-svg').first.wait_for(timeout=30000)
                            page.wait_for_timeout(150)
                            plot.screenshot(path=str(visual_directory/f'{index:02}-{label}-chart-{chart_index+1}.png'))
                statuses[name] = checks
            evidence = dict(run_id=run_id, platform=platform.platform(),
                            dashboard_sha256=hashlib.sha256(b''.join((root/path).read_bytes() for path in ('dashboard/app.py','dashboard/styles.css','.streamlit/config.toml','src/harvestiq/store.py','src/harvestiq/presentation.py'))).hexdigest(),
                            server_ready_seconds=round(ready,3),
                            browser_page_setup_seconds=round(page_setup,3),
                            document_ready_seconds=round(document_ready,3),
                            first_render_from_server_launch_seconds=round(first_render,3),
                            first_view_ready_seconds=round(first_view,3),
                            slow_frontend_resources=page.evaluate("performance.getEntriesByType('resource').filter(e=>e.duration>150).map(e=>({path:new URL(e.name).pathname,milliseconds:Math.round(e.duration)}))"),
                            startup_under_five_seconds=first_view<5,
                            pages=statuses,
                            timing_scope='Fresh server and browser context, prelaunched Chrome; populated KPI and first chart SVG visible')
            target = root/'private'/('dashboard_startup_qa.json' if args.startup_only else 'dashboard_browser_qa.json')
            target.write_text(json.dumps(evidence,indent=2)+'\n')
            print(json.dumps(evidence,indent=2))
        finally:
            server.terminate()
            server.wait(timeout=15)
            browser.close()


if __name__=='__main__':
    main()
