import os
from pathlib import Path
from playwright.sync_api import sync_playwright
base=os.environ.get('NEWSLETTER_BASE','http://127.0.0.1:8000').rstrip('/')
with sync_playwright() as pw:
    browser=pw.chromium.launch()
    for width in (1440,390):
        page=browser.new_page(viewport={'width':width,'height':900})
        for prefix in ('','ko/'):
            archive=base+'/'+prefix+'newsletter/'
            response=page.goto(archive,wait_until='domcontentloaded')
            assert response and response.ok,archive
            links=page.locator('[data-panel="issues"] .nl-card h2 a')
            urls=[links.nth(i).get_attribute('href') for i in range(links.count())]
            assert urls,archive
            page.locator('[data-mode="articles"]').click()
            assert page.locator('[data-panel="articles"]').is_visible()
            for url in urls:
                response=page.goto(base+url,wait_until='domcontentloaded')
                assert response and response.ok,url
                assert page.locator('.nl-body article[id]').count()>0
                assert page.locator('#editorial-statistics-notes').count()==0
                assert page.locator('.nl-cover').count()==0
                for img in page.locator('.nl-body img').all():
                    img.scroll_into_view_if_needed()
                    img.evaluate("(el) => el.decode()")
                    assert img.evaluate("(el) => el.naturalWidth > 0")
                target=url.removeprefix('/ko') if prefix else '/ko'+url
                assert page.locator('.language-switcher a[href="'+target+'"]').count()>0
                response=page.goto(base+target,wait_until='domcontentloaded')
                assert response and response.ok,target
                print('PASS',width,url,target)
        page.close()
    browser.close()
