import json, pathlib, time, urllib.parse, urllib.request
from playwright.sync_api import sync_playwright
artifacts = pathlib.Path('artifacts'); artifacts.mkdir(exist_ok=True)
base = 'http://127.0.0.1:3000'
for _ in range(40):
    try:
        with urllib.request.urlopen(base+'/api/health', timeout=3) as r:
            if json.load(r)['database'] == 'ok': break
    except (OSError, KeyError): pass
    time.sleep(2)
else: raise RuntimeError('Grafana not ready')
for _ in range(4):
    for _ in range(3):
        urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=4).close()
    time.sleep(6)
query = urllib.parse.urlencode({'query': 'sum(rate(lab_http_requests_total[1m]))'})
with urllib.request.urlopen('http://127.0.0.1:9090/api/v1/query?'+query, timeout=5) as r:
    rows = json.load(r)['data']['result']; assert rows and float(rows[0]['value'][1]) > 0
with sync_playwright() as p:
    browser = p.chromium.launch(headless=True, args=['--lang=en-US'])
    page = browser.new_page(viewport={'width': 1440, 'height': 950}, device_scale_factor=1, locale='en-US', timezone_id='UTC')
    page.on('pageerror', lambda error: print('Grafana page error:', error))
    try:
        response = page.request.post(base+'/login', data={'user': 'admin', 'password': 'local_demo_only'}, headers={'Content-Type': 'application/json'})
        assert response.ok, f'Grafana login failed: {response.status}'
        response = page.request.put(base+'/api/user/preferences', data={'language': 'en-US', 'timezone': 'utc', 'theme': 'dark'})
        print('Grafana preferences:', response.status)
        response = page.request.get(base+'/api/dashboards/uid/lab-api')
        assert response.ok, f'Dashboard API failed: {response.status}'
        page.goto(base+'/d/lab-api/local-api-health?orgId=1&from=now-5m&to=now&refresh=5s', wait_until='domcontentloaded')
        print('Chromium locale:', page.evaluate('navigator.language'), page.evaluate('Intl.DateTimeFormat().resolvedOptions().locale'))
        page.get_by_text('API scrape availability',exact=True).first.wait_for(timeout=45000)
        page.get_by_text('Responses per second by status',exact=True).first.wait_for(timeout=45000)
        page.locator('canvas').first.wait_for(state='visible',timeout=30000)
        page.wait_for_timeout(3000)
        assert page.get_by_text('No data',exact=True).count() == 0
        page.screenshot(path=str(artifacts/'grafana.png'),full_page=True)
    except Exception:
        print('Dashboard URL:', page.url)
        print('Dashboard body:', page.locator('body').inner_text(timeout=5000)[:1500])
        page.screenshot(path=str(artifacts/'grafana-debug.png'),full_page=True)
        raise
    finally:
        browser.close()
print('Grafana rendered and actual screenshot captured')
