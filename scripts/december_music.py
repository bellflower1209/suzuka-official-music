"""2026-12-13 store releases, independent of video and premiere history."""
import json
import re
import unicodedata
import xml.etree.ElementTree as ET

from build_v6_growth_preview import SITE, e, encoded, link, page

NEWS = 'news/december-music-20261213/'
DATA = 'assets/data/'
DATE = '2026-12-13'
STAMP = DATE + 'T10:19:00+09:00'


def identity(item):
    title = unicodedata.normalize('NFKC', item['title']).casefold()
    return item['artistSlug'], re.sub(r'[\s、。♡♥❤！!,.\ufe0f]', '', title)


def store_page(files, item, work):
    route = work['releaseUrl']
    url = SITE + '/' + route
    title = item['title']
    graph = {'@type': 'MusicRecording', '@id': url+'#recording', 'name': title, 'url': url,
             'byArtist': {'@id': SITE+'/artists/'+item['artistSlug']+'/#artist'},
             'datePublished': item['date']}
    body = '<section class="sz-block"><h2>'+e(item['date'])+'　'+e(item['kind'])+' 開始</h2>'
    if item.get('artwork'):
        graph['image'] = item['artwork']
    if 'tracks' in item:
        graph.update({'@type': 'MusicAlbum', '@id': url+'#album', 'numTracks': len(item['tracks']),
                      'albumReleaseType': 'https://schema.org/EPRelease'})
        body += '<ol>'+''.join('<li>'+e(t)+'</li>' for t in item['tracks'])+'</ol>'
    body += '<div class="sz-links">'+link(item['spotify'], 'Spotifyで聴く')
    if item.get('apple'):
        body += link(item['apple'], 'Apple Musicで聴く')
    body += '</div></section>'
    files[route+'index.html'] = page(title+'｜'+item['artist'], work['description'], route, body,
                                     files, image=work['coverImage'], graph=graph)


def apply(files, source):
    data = json.loads((source/'20261213.json').read_text())
    rows, plans = data['streams'], data['scheduled']
    news = data['news']
    title, intro = news['title'], news['paragraphs'][0]
    docs = {key: json.loads(files[DATA+key+'.json']) for key in
            ('creator-cms', 'releases-catalog', 'upcoming-releases', 'release-links', 'search-v31')}
    cms, catalog = docs['creator-cms'], docs['releases-catalog']
    search = docs['search-v31']['documents']
    refs = docs['release-links']['releases']
    works = {w['slug']: w for w in cms['releases']}
    routes = [NEWS]
    published = {x['slug'] for x in rows if 'artwork' in x or 'tracks' in x}
    for item in rows:
        slug, artist, name = item['slug'], item['artistSlug'], item['title']
        day, url = item['date'], item['url']
        route = 'releases/'+slug+'/'
        matches = [s for s, w in works.items() if identity(w) == identity(item)]
        if matches != ([slug] if slug in works else []):
            raise ValueError('Cross-check release identity: '+slug+' '+str(matches))
        # A store announcement can be linked directly without creating
        # a catalog record before its single jacket has been verified.
        if not item.get('artwork') and 'tracks' not in item:
            continue
        item['route'] = route
        new = slug not in works
        if new:
            if route+'index.html' in files:
                raise ValueError('Existing release route: '+route)
            work = dict(id=slug, slug=slug, title=name, displayTitle=name, artist=item['artist'],
                        artistSlug=artist, artistSlugs=[artist], artistType='Person', status='published',
                        releaseDate=day, publishedAt=day, releaseYear=2026, releaseUrl=route,
                        genres=[], themes=[], tags=[name,item['artist']], searchKeywords=item.get('tracks', []),
                        youtubeUrl='', duration=0, lyricsAvailable=False, lyricsVerified=False, relatedReleases=[],
                        publicationEvidenceType='verified-streaming-only', releaseType='EP' if 'tracks' in item else 'single',
                        description=f'{item["artist"]}「{name}」{day} 配信開始。{item["kind"]}。')
            if 'tracks' in item:
                work['tracks'] = item['tracks']
            works[slug] = work
            cms['releases'].append(work)
            routes.append(route)
            search.append(dict(type='Release',contentType='release',title=name,description=work['description'],
                               url=route,keywords=work['tags']+work['searchKeywords']))
        w = works[slug]
        stream = dict(status='published', releaseDate=day, linkcoreUrl=url, timezone='Asia/Tokyo',
                      verifiedOn=DATE, officialStreamingTitle=name, spotifyUrl=item['spotify'])
        w['streamingRelease'] = stream
        if 'scheduledStreamingRelease' in w:
            w['scheduledStreamingRelease'] = stream
        if 'artwork' in item:
            cover = item['artwork']
            stream['artworkSource'] = cover
            w.update(coverImage=cover, formalJacketImage=cover, coverSource=cover,
                     coverAlt=f'{item["artist"]}「{name}」配信ジャケット',
                     artworkStatus='verified-public-linkcore',imageRole='official-linkcore-artwork')
        elif 'tracks' in item:
            w.update(coverImage='assets/cinema/enomoto-mia-768.webp',coverAlt='榎本魅愛の世界「恋の宮殿」',
                     imageRole='world-artwork')
        else:
            raise ValueError('Missing single artwork: '+slug)
        if new:
            store_page(files, item, w)
        else:
            key = route+'index.html'
            text = files[key].decode().replace('シングル配信 予定', 'シングル配信 開始')
            text = text.replace('公式動画・公開予定', '公式動画・配信情報')
            if slug == 'hontou-no-kotoba':
                old = '2026年12月9日 ストリーミング配信予定'
                now = '2026年12月9日配信｜Spotifyで配信中'
                w['description'] = w['description'].replace(old, now)
                text = text.replace(old, now).replace('配信予定を見る', '配信サービスで聴く')
                for doc in search:
                    if doc.get('url') == route:
                        doc['description'] = w['description']
            if slug == 'ai-demo-wakaranai':
                text = text.replace('チャンネル移行中です。公式アーティストチャンネルで順次公開予定。',
                                    '公式アーティストチャンネルで公式音源を公開中です。')
                w['videoCtaLabel'] = '公式音源を聴く'
            files[key] = text.encode()
        ref = next((r for r in refs if r['slug']==slug), None)
        if ref is None:
            ref = dict(slug=slug,artistSlug=artist,artist=item['artist'],title=name,releasePage=route,
                       status='published',playerEnabled=False,youtubeUrl=w.get('youtubeUrl',''))
            refs.append(ref)
        ref.update(linkcoreUrl=url,image=w['coverImage'])
    refs.sort(key=lambda r:r['slug'])
    existing = {r['slug'] for r in catalog['releases']}
    catalog['releases'] = [{**r, **works[r['slug']]} if r['slug'] in published else r for r in catalog['releases']]
    catalog['releases'].extend(works[r['slug']] for r in rows if r['slug'] in published and r['slug'] not in existing)
    pending = [w for w in cms['upcoming'] if w['slug'] not in published]
    schedule = [w for w in cms['streamingSchedule'] if w['slug'] not in published] + plans
    for d in (cms, catalog):
        d.update(upcoming=pending,streamingSchedule=schedule)
    docs['upcoming-releases'].update(releases=pending,streamingSchedule=schedule)
    cms['news'].insert(0,dict(slug=NEWS.split('/')[1], title=title,publishedAt=STAMP,
                              description=intro,status='published',homeFeatured=True,siteAnnouncement=True))
    search.append(dict(type='News',contentType='news',title=title,description=intro,url=NEWS,
                       keywords=[x['title'] for x in rows+plans]))
    for key, obj in docs.items():
        obj['updatedAt'] = STAMP
        files[DATA+key+'.json'] = encoded(obj)
    files[DATA+'official-activity-20261213.json'] = encoded(data)
    update_grids(files, rows, works)
    render_listings(files, data)
    # Register only canonical pages through the same discovery step as the November edition.
    sitemap = files['sitemap.xml'].decode()
    lines = ''.join('  <url><loc>'+SITE+'/'+r+'</loc></url>\n' for r in routes)
    files['sitemap.xml'] = sitemap.replace('</urlset>',lines+'</urlset>').encode()
    ns = '{http://www.w3.org/2005/Atom}'
    feed = ET.fromstring(files['feed.xml'])
    feed.find(ns+'updated').text = STAMP
    entry = ET.Element(ns+'entry')
    for tag, value in dict(id=SITE+'/'+NEWS,title=title,updated=STAMP,summary=intro).items():
        ET.SubElement(entry,ns+tag).text = value
    ET.SubElement(entry,ns+'link',{'href':SITE+'/'+NEWS})
    feed.insert(list(feed).index(feed.find(ns+'entry')),entry)
    ET.register_namespace('',ns[1:-1])
    files['feed.xml'] = ET.tostring(feed,encoding='utf-8',xml_declaration=True)


def update_grids(files, rows, works):
    """Use one card per work and retain the previous selections after the new ones."""
    def card(item):
        r = works[item['slug']]
        image = r['coverImage']
        if not image.startswith('https://'):
            image = '/'+image
        route = '/'+r['releaseUrl']
        return (f'<article class="growth-card" data-release-id="{r["slug"]}" data-source-section="growth_music">'
                f'<a class="growth-cover" href="{route}"><img src="{e(image)}" alt="{e(r["coverAlt"])}" '
                'width="480" height="480" loading="lazy" decoding="async"></a><div class="growth-card-copy">'
                f'<p class="growth-kicker">{e(item["kind"])} · <time datetime="{item["date"]}">{item["date"]}</time></p>'
                f'<h3><a href="{route}">{e(r["title"])}</a></h3><p>{e(r["artist"])}</p><div class="growth-actions">'
                +link(item['url'],'配信サービスで聴く',action='streaming',slug=r['slug'],artist=r['artistSlug'],service='linkcore')
                +link(route,'作品ページ',cls='growth-text-link')+'</div></div></article>')

    for artist in ('enomoto-mia','michiru',None):
        key = 'worlds/'+artist+'/index.html' if artist else 'index.html'
        name = 'music' if artist else 'listen'
        items = [r for r in rows if 'route' in r and (not artist or r['artistSlug']==artist)]
        def change(match):
            section = match[0]
            for r in items:
                section = re.sub('<article [^>]*data-release-id="'+r['slug']+'".*?</article>', '',section,flags=re.S)
            grid = '<div class="growth-grid">'
            if grid not in section:
                raise ValueError('Missing grid '+key)
            section = section.replace(grid,grid+''.join(card(r) for r in items),1)
            count = section.count('data-release-id="')
            return re.sub(r'\d+ WORKS',str(count)+' WORKS',section)
        pattern = '<section [^>]*id="'+name+'".*?</section>'
        text, n = re.subn(pattern,change,files[key].decode(),count=1,flags=re.S)
        if n!=1:
            raise ValueError('Missing music section '+key)
        files[key] = text.encode()


def render_listings(files, data):
    news, rows, plan = data['news'], data['streams'], data['scheduled'][0]
    title = news['title']
    def listing(artist=None):
        items = []
        for r in rows:
            if artist and artist != r['artistSlug']:
                continue
            name = r['artist']+'「'+r['title']+'」'
            dest = '/'+r['route'] if 'route' in r else r['spotify']
            items.append('<article><time datetime="'+r['date']+'">'+r['date'].replace('-','.')+'　'+e(r['kind'])+
                         '</time><h3>'+link(dest,name,cls='growth-text-link')+'</h3>'+
                         link(r['url'],'配信サービスで聴く',cls='growth-text-link')+'</article>')
        return ('<section class="growth-section"><h2>12月の配信作品</h2><div class="growth-news">'+
                ''.join(items)+'</div></section>')
    future = ('<section class="growth-section"><h2>次の配信予定</h2><p>2026.12.21　配信予定</p>'
              '<h3>榎本魅愛『perfume』</h3>'+link(plan['url'],'配信情報・事前登録はこちら')+'</section>')
    headline = ('<article><time datetime="'+DATE+'">'+DATE+'</time><h3>'+link('/'+NEWS,title)+'</h3></article>')
    story = ('<section class="sz-block"><time datetime="'+DATE+'">2026.12.13</time><h1>'+e(title)+'</h1>'+
             ''.join('<p>'+e(p)+'</p>' for p in news['paragraphs'])+'</section>'+listing()+future)
    files[NEWS+'index.html'] = page(title,news['paragraphs'][0],NEWS,story,files)
    for path in ('index.html','news/index.html'):
        marker = '<div class="growth-news">'
        text = files[path].decode()
        if marker not in text:
            raise ValueError(path)
        files[path] = text.replace(marker,marker+headline,1).encode()
    path = 'discography/index.html'
    marker = '<section class="explore-shell"'
    files[path] = files[path].decode().replace(marker,listing()+marker,1).encode()

    def update_plan(path, heading, body):
        text = files[path].decode()
        def replace(match):
            # Preserve premiere times and destinations without asserting publication.
            keep = [li for li in re.findall('<li>.*?</li>',match[0],re.S) if 'シングル配信' not in li]
            past = ('<section class="growth-section"><h2>プレミア公開の告知記録（JST）</h2><ul>'+
                    ''.join(keep)+'</ul></section>') if keep else ''
            return body+past
        pattern = '<section class="growth-section"><h2>'+re.escape(heading)+'</h2>.*?</section>'
        text, n = re.subn(pattern,replace,text,count=1,flags=re.S)
        if n != 1:
            raise ValueError('Missing schedule in '+path)
        files[path] = text.encode()
    update_plan('schedule/index.html','プレミア公開・配信予定（JST）',future+listing())
    for artist in ('enomoto-mia','michiru'):
        for folder in ('artists','worlds'):
            update_plan(folder+'/'+artist+'/index.html','公開予定',
                        listing(artist)+(future if artist=='enomoto-mia' else ''))


def validate(files, source):
    data = json.loads((source/'20261213.json').read_text())
    catalog = json.loads(files[DATA+'releases-catalog.json'])
    home = files['index.html'].decode()
    features = files['features/index.html'].decode()
    edition = json.loads((source/'edition.json').read_text())
    def check(ok, message):
        if not ok:
            raise ValueError(message)
    check(edition['feature']['title'] in home and all(url in features and url in home
          for url, _ in edition['feature']['listen']), 'Missing featured links')
    check('ふたつの「いい」。' in features,'Missing feature archive')
    shelf = home.split('新着の音楽</h2>',1)[1].split('</section>',1)[0]
    entries = {r['slug']: r for r in data['streams']}
    expected = [('/releases/'+slug+'/' if 'artwork' in entries[slug] else entries[slug]['url'])
                for slug in edition['newMusic']]
    check(re.findall('class="sz-track" href="([^"]+)"',shelf)==expected, 'New music order')
    check('/'+NEWS in home and '/'+NEWS in files['news/index.html'].decode(),'News card')
    for item in data['streams']:
        slug, artist = item['slug'], item['artistSlug']
        matches = [w for w in catalog['releases'] if identity(w)==identity(item)]
        if 'artwork' not in item and 'tracks' not in item:
            check(not matches and item['url'] in home, 'Check store notice '+slug)
            continue
        check(len(matches)==1 and matches[0]['status']=='published', 'Duplicate or missing '+slug)
        r = matches[0]
        world = files['worlds/'+artist+'/index.html'].decode()
        grid = re.search('<section [^>]*id="music".*?</section>',world,re.S)[0]
        check(grid.count('data-release-id="'+slug+'"')==1, 'World card '+slug)
        detail = files[r['releaseUrl']+'index.html'].decode()
        check(item['url'] in detail.split('class="sz-record"',1)[1].split('</section>',1)[0], 'Missing CTA '+slug)
        check('シングル配信 予定' not in detail, 'Stale streaming date '+slug)
        for path in (NEWS,'discography/','schedule/','worlds/'+artist+'/','artists/'+artist+'/'):
            page_text = files[path+'index.html'].decode()
            check(item['url'] in page_text and '/'+r['releaseUrl'] in page_text, path+slug)
    h = files['releases/hontou-no-kotoba/index.html'].decode()
    check('Spotifyで配信中' in h and '配信予定を見る' not in h and 'プレミア公開 予定' in h, 'Review video status')
    ai = files['releases/ai-demo-wakaranai/index.html'].decode()
    check('WHAxvBL_Cxg' in ai and '公式アーティストチャンネルで順次公開予定' not in ai, 'Review AI audio')
    check(data['scheduled'][0]['url'] in home and 'perfume' not in {r['slug'] for r in catalog['releases']},
          'Check next release')
    print('December music: verified new releases, upcoming single, news and feature archive')
