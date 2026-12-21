import os,json,time
seen={}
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
            cards = page.locator('[data-panel="issues"] .nl-card')
            assert cards.count() == len(urls)
            assert cards.first.evaluate("e=>e.classList.contains('nl-latest')")
            assert page.locator('.nl-latest').count() == 1
            assert page.locator('.nl-previous').count() == int(len(urls) > 1)
            covers = {}
            for card in cards.all():
                assert card.evaluate("e=>e.clientWidth >= e.parentElement.clientWidth-4 && e.scrollWidth <= e.clientWidth+1")
                cover = card.locator('img.nl-cover')
                assert cover.count() == 1 and cover.get_attribute('alt').strip()
                cover.evaluate("img=>{img.loading='eager';return img.decode()}")
                covers[card.locator('h2 a').get_attribute('href')] = cover.get_attribute('src')
                assert cover.evaluate("img=>img.naturalWidth>0")
                assert card.locator('h2 a').inner_text().strip() != page.locator('.nl > h2').first.inner_text().strip()
            page.locator('[data-mode="articles"]').click()
            assert page.locator('[data-panel="articles"]').is_visible()
            for url in urls:
                volume=url.strip('/').split('/')[-1]
                manifest=json.loads(Path('newsletter-media/'+volume+'.json').read_text())
                revision=manifest.get('revision')
                for attempt in range(7):
                    response=page.goto(base+url+('?rev='+revision if revision else ''),wait_until='domcontentloaded')
                    if not revision or page.locator('[data-media-revision="'+revision+'"]').count(): break
                    if attempt==6: raise AssertionError('Stale deployment '+url)
                    time.sleep(6)
                assert covers[url] in page.locator('#cover-stories article figure img').evaluate_all(
                    "nodes=>nodes.map(img=>img.getAttribute('src'))"), (url, 'Cover mismatch')
                actual=page.locator('.nl-body article[id]').evaluate_all('''nodes=>Object.fromEntries(nodes.map(a=>[a.id,[...a.querySelectorAll("img,iframe,video")].map(x=>x.getAttribute("src"))]))''')
                assert set(actual)=={a['id'] for a in manifest['articles']}
                page.locator('.nl-toc-all').click()
                nav_ids=page.locator('.nl-toc ul a:not(.nl-toc-jump)').evaluate_all("links=>links.map(a=>a.hash.slice(1))")
                assert list(actual)==[key for key in nav_ids if key in actual],(url,nav_ids)
                assert page.locator('.nl-toc ol details:not([open])').count()==0
                page.locator('.nl-toc-all').click()
                assert page.locator('.nl-toc ol details[open]').count()==0
                chapter=page.locator('.nl-toc ol summary').first
                chapter.click()
                entry=page.locator('.nl-toc ul a').first
                entry.click()
                page.locator('.nl-toc a[aria-current]').wait_for(timeout=4000)
                assert page.url.endswith(entry.get_attribute('href'))
                for article in manifest['articles']:
                    aid=article['id']; assets=actual[aid]
                    expected=article.get('approved_media',[])+article.get('approved_data',[])
                    reviewed=page.locator('#'+aid+' [data-reviewed]')
                    assert reviewed.count()==len(expected),(aid,assets)
                    if 'inline' in article:
                        assert all(s in assets for s in article['inline']) and len(assets)==len(expected)+len(article['inline']),(aid,assets)
                    for spec in article.get('approved_media',[]):
                        if spec['kind'].startswith('external_'):
                            assert spec['url'] in assets
                            if spec.get('lead'): assert assets[0]==spec['url']
                        if 'file' in spec: assert any(s.endswith('/'+spec['file']) for s in assets)
                        if spec['kind'] in ('vimeo','youtube'): assert any(s.endswith('/'+spec['url']) for s in assets)
                    if assets:
                        hero=page.locator('#'+aid+' > h3:first-child + figure')
                        assert hero.count()==1,(aid,'Missing lead')
                        source=hero.locator('img,video,iframe').first.get_attribute('src')
                        assert source==assets[0],(aid,'Unexpected first media')
                        if article.get('lead_inline'): assert source==article['lead_inline']
                        for spec in article.get('approved_media',[]):
                            if spec.get('lead') and spec.get('file'): assert source.endswith('/'+spec['file'])
                    assert assets and assets[0], (url, aid, 'Missing article visual')
                assert seen.setdefault(volume,actual)==actual,(url,'media mismatch')
                print('Media',url,{k:len(v) for k,v in actual.items()})
                for frame in page.locator('.nl-body iframe').all():
                    frame.scroll_into_view_if_needed()
                    src=frame.get_attribute('src')
                    player=frame.element_handle().content_frame()
                    try:
                        player.locator('video').first.wait_for(state='attached',timeout=6000)
                        print('Embedded player detected',src,'playback not requested')
                    except Exception:
                        print('::warning::Check external player manually',src)
                for video in page.locator('.nl-body video').all():
                    if video.get_attribute('src').startswith('https://'):
                        assert video.get_attribute('controls') is not None and video.get_attribute('playsinline') is not None
                        try:
                            video.evaluate('''async v=>{
                                const poster=new Image(); poster.src=v.poster; await poster.decode();
                                v.muted=true;
                                await new Promise((ok,fail)=>{
                                    const timer=setTimeout(()=>fail(Error('Playback timeout')),18000);
                                    v.ontimeupdate=()=>{if(v.currentTime>0.05){clearTimeout(timer);v.pause();ok()}};
                                    v.play().catch(fail);
                                });
                            }''')
                            print('Playback PASS',video.get_attribute('src'))
                        except Exception as e:
                            print('::warning::Remote playback check failed',video.get_attribute('src'),str(e)[:160])
                    else:
                        video.evaluate('v=>new Promise((ok,fail)=>{if(v.readyState)return ok();v.onloadedmetadata=ok;v.onerror=fail;v.load();setTimeout(fail,12000)})')

                assert response and response.ok,url
                assert page.locator('.nl-body article[id]').count()>0
                assert page.locator('#editorial-statistics-notes').count()==0
                assert page.locator('.nl-cover').count()==0
                for img in page.locator('.nl-body img').all():
                    img.scroll_into_view_if_needed()
                    img.evaluate("(el) => {el.loading='eager';return el.decode()}")
                    assert img.evaluate("(el) => el.naturalWidth > 0")
                first=page.locator('.nl-body figure img').first
                if first.count():
                    first.click()
                    page.locator('.nl-gallery[open]').wait_for(timeout=5000)
                    page.keyboard.press('Escape')
                target=url.removeprefix('/ko') if prefix else '/ko'+url
                assert page.locator('.language-switcher a[href="'+target+'"]').count()>0
                response=page.goto(base+target,wait_until='domcontentloaded')
                assert response and response.ok,target
                print('PASS',width,url,target)
        page.close()
    browser.close()
