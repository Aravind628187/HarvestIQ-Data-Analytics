"""Local browser QA; writes timings/status only, never screenshots or row values.

Run after publishing a private dataset. Chrome must already be installed.
"""
import argparse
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
            page = browser.new_page(viewport={'width': 1440, 'height': 1000})
            page.goto(url)
            page.get_by_text('Allocated sold weight', exact=True).wait_for(timeout=30000)
            first_render = time.perf_counter()-started
            statuses = {}
            for name in PAGES:
                page.locator('[data-testid="stSidebar"]').get_by_text(name, exact=True).click()
                heading = 'Storage decision calculator' if name==PAGES[-1] else name
                page.get_by_role('heading', name=heading, exact=True).wait_for(timeout=30000)
                # Wait for the Streamlit script to finish, not only its heading.
                page.locator('[data-testid="stStatusWidget"]').wait_for(state='hidden', timeout=30000)
                if page.locator('[data-testid="stException"]').count():
                    raise RuntimeError('A dashboard page raised an exception')
                if page.get_by_text('This view could not be loaded.', exact=False).count():
                    raise RuntimeError('A dashboard page failed to load')
                statuses[name] = 'passed'
            page.set_viewport_size({'width': 390, 'height': 844})
            overflow = page.evaluate('Math.max(0,document.documentElement.scrollWidth-innerWidth)')
            if overflow:
                raise RuntimeError('Mobile viewport has horizontal overflow')
            evidence = dict(run_id=run_id, platform=platform.platform(),
                            server_ready_seconds=round(ready,3),
                            first_render_from_server_launch_seconds=round(first_render,3),
                            startup_under_five_seconds=first_render<5,
                            pages=statuses, mobile_horizontal_overflow_px=overflow,
                            timing_scope='Fresh server, prelaunched Chrome, populated executive KPI visible; single local sample')
            target = root/'private/dashboard_browser_qa.json'
            target.write_text(json.dumps(evidence,indent=2)+'\n')
            print(json.dumps(evidence,indent=2))
        finally:
            server.terminate()
            server.wait(timeout=15)
            browser.close()


if __name__=='__main__':
    main()
