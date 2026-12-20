"""Apply the approved 2026-12-20 additions without revising prior premiere records."""
import json
import re
import xml.etree.ElementTree as ET

from build_v6_growth_preview import SITE, e, encoded, link, page
from december_music import identity

DATE = '2026-12-20'
STAMP = DATE + 'T00:00:00+09:00'
NEWS = 'news/december-music-20261220/'
DATA = 'assets/data/'


def apply(files, source):
    data = json.loads((source / '20261220.json').read_text())
    rows, plans = data['works'], data['scheduled']
    docs = {key: json.loads(files[DATA+key+'.json']) for key in
            ('creator-cms', 'releases-catalog', 'upcoming-releases', 'release-links', 'search-v31')}
    cms, catalog = docs['creator-cms'], docs['releases-catalog']
    works = {w['slug']: w for w in cms['releases']}
    refs, search = docs['release-links']['releases'], docs['search-v31']['documents']
    initial = set(works)
    additions = []
    for item in rows:
        slug, artist, name = item['slug'], item['artistSlug'], item['title']
        route, day = 'releases/'+slug+'/', item['date']
        if slug in works or route+'index.html' in files or any(identity(w)==identity(item) for w in works.values()):
            raise ValueError('Duplicate work: '+slug)
        cover, formal = item['artwork'], item.get('formalJacket', False)
        desc = item['description']
        work = dict(id=slug, slug=slug, title=name, displayTitle=name, artist=item['artist'],
                    artistSlug=artist, artistSlugs=[artist], artistType='MusicGroup' if artist=='tetsuhige' else 'Person',
                    status='published', releaseDate=day, publishedAt=day, releaseYear=2026, releaseUrl=route,
                    genres=[], themes=[], tags=[name,item['artist']], searchKeywords=[name,item['artist']],
                    youtubeUrl=item['video'], duration=item['seconds'], lyricsAvailable=False, lyricsVerified=False,
                    relatedReleases=[], releaseType='single', description=desc,
                    officialSource=item['video'], videoListingDate=item['videoDate'],
                    videoCtaLabel='公式音源を聴く', coverImage=cover, coverSource=item['artworkSource'],
                    coverAlt=item['artist']+'「'+name+'」'+('配信ジャケット' if formal else '公式YouTubeサムネイル'),
                    imageRole='official-store-artwork' if formal else 'official-youtube-thumbnail',
                    artworkStatus='verified-public-store' if formal else 'pending-formal-jacket')
        if formal:
            work['formalJacketImage'] = cover
        body = '<section class="growth-section growth-release"><h1>'+e(name)+'</h1><p>'+e(desc)+'</p>'
        body += '<p>'+e(item['videoDate'])+(' YouTube掲載日' if item.get('stream') else ' 公式音源公開')+'</p>'+link(item['video'],'公式音源を聴く')
        if not item.get('stream'):
            work['videoPublishedAt'] = item['videoDate']
        if item.get('shorts'):
            work.update(shortsUrl=item['shorts'], relatedShorts=[item['shorts']])
            body += link(item['shorts'],'公式Shortsを見る')
        if item.get('stream'):
            s = item['stream']
            stream = dict(status='published',releaseDate=day,linkcoreUrl=s['url'],timezone='Asia/Tokyo',
                          verifiedOn=DATE,officialStreamingTitle=name,spotifyUrl=s['spotify'],appleMusicUrl=s['apple'])
            work['streamingRelease'] = stream
            body += '<p>'+day+' 配信開始</p>'+link(s['url'],'配信サービスで聴く')
            body += link(s['spotify'],'Spotifyで聴く')+link(s['apple'],'Apple Musicで聴く')
        if item.get('plan'):
            plan = item['plan']
            work['scheduledStreamingRelease'] = dict(status='scheduled',releaseDate=plan['releaseDate'],
                linkcoreUrl=plan['url'],timezone='Asia/Tokyo',verifiedOn=DATE,officialStreamingTitle=name)
            body += '<p>'+plan['releaseDate']+' 配信予定</p>'+link(plan['url'],'配信情報・事前登録はこちら')
        body += '</section>'
        url = SITE+'/'+route
        files[route+'index.html'] = page(name+'｜'+item['artist'],desc,route,body,files,image=cover,
            graph={'@type':'MusicRecording','@id':url+'#recording','name':name,'url':url,'image':cover,
                   'byArtist':{'@id':SITE+'/artists/'+artist+'/#artist'},'datePublished':day})
        cms['releases'].append(work); catalog['releases'].append(work); works[slug]=work; additions.append(work)
        ref = dict(slug=slug,artistSlug=artist,artist=item['artist'],title=name,releasePage=route,status='published',
                   playerEnabled=False,youtubeUrl=item['video'],image=cover)
        if item.get('stream'): ref['linkcoreUrl']=item['stream']['url']
        if item.get('shorts'): ref['shortsUrl']=item['shorts']
        refs.append(ref)
        search.append(dict(type='Release',contentType='release',title=name,description=desc,url=route,keywords=work['tags']))
    refs.sort(key=lambda x:x['slug'])
    for d in (cms,catalog,docs['upcoming-releases']):
        schedule = d['streamingSchedule']
        if any(x['slug'] in {p['slug'] for p in plans} for x in schedule):
            raise ValueError('Duplicate plan')
        d['streamingSchedule'] = schedule+plans
    title, intro = data['news']['title'], data['news']['paragraphs'][0]
    cms['news'].insert(0,dict(slug=NEWS.split('/')[1],title=title,publishedAt=STAMP,description=intro,
                              status='published',homeFeatured=True,siteAnnouncement=True))
    search.append(dict(type='News',contentType='news',title=title,description=intro,url=NEWS,keywords=[r['title'] for r in rows]))
    for key,doc in docs.items():
        doc['updatedAt']=STAMP
        files[DATA+key+'.json']=encoded(doc)
    files[DATA+'official-activity-20261220.json']=encoded(data)
    def card(item):
        w=works[item['slug']]
        route='/'+w['releaseUrl']
        label='配信' if item.get('stream') else '公式音源'
        primary=item['stream']['url'] if item.get('stream') else item['video']
        return ('<article class="growth-card" data-release-id="'+w['slug']+'" data-source-section="growth_music">'
                '<a class="growth-cover" href="'+route+'"><img src="'+e(w['coverImage'])+'" alt="'+e(w['coverAlt'])+'" '
                'width="480" height="480" loading="lazy" decoding="async"></a><div class="growth-card-copy">'
                '<p class="growth-kicker">'+label+' · <time datetime="'+item['date']+'">'+item['date']+'</time></p>'
                '<h3><a href="'+route+'">'+e(w['title'])+'</a></h3><p>'+e(w['artist'])+'</p><div class="growth-actions">'
                +link(primary,'配信サービスで聴く' if item.get('stream') else '公式音源を聴く')
                +link(route,'作品ページ',cls='growth-text-link')+'</div></div></article>')
    for artist in ('tetsuhige','michiru',None):
        path='worlds/'+artist+'/index.html' if artist else 'index.html'
        name='music' if artist else 'listen'
        items=[r for r in rows if artist is None or r['artistSlug']==artist]
        def change(m):
            section=m[0]
            marker='<div class="growth-grid">'
            if marker not in section: raise ValueError('Missing grid '+path)
            section=section.replace(marker,marker+''.join(card(r) for r in items),1)
            return re.sub(r'\d+ WORKS',str(section.count('data-release-id="'))+' WORKS',section)
        txt,n=re.subn('<section [^>]*id="'+name+'".*?</section>',change,files[path].decode(),count=1,flags=re.S)
        if n!=1: raise ValueError('Missing music section '+path)
        files[path]=txt.encode()
    def listing(items):
        return ('<section class="growth-section"><h2>12月20日更新・新着作品</h2><div class="growth-grid">'
                +''.join(card(item) for item in items)+'</div></section>')
    future='<section class="growth-section"><h2>12月28日の配信予定</h2><p>妃みちる『あの日の私』</p>'+link(plans[0]['url'],'配信情報・事前登録はこちら')+'</section>'
    story='<section class="sz-block"><time datetime="'+DATE+'">2026.12.20</time><h1>'+e(title)+'</h1>'+''.join('<p>'+e(p)+'</p>' for p in data['news']['paragraphs'])+'</section>'
    files[NEWS+'index.html']=page(title,intro,NEWS,story+listing(rows)+future,files)
    headline='<article><time datetime="'+DATE+'">'+DATE+'</time><h3>'+link('/'+NEWS,title)+'</h3></article>'
    for path in ('index.html','news/index.html'):
        marker='<div class="growth-news">'
        if marker not in files[path].decode(): raise ValueError(path)
        files[path]=files[path].decode().replace(marker,marker+headline,1).encode()
    for path in ('discography/index.html','schedule/index.html','releases/index.html','gallery/index.html'):
        marker='</main>'
        # The release directory already receives the entire catalog in build_official.
        if path=='releases/index.html': continue
        content=listing(rows)+(future if path=='schedule/index.html' else '')
        files[path]=files[path].decode().replace(marker,content+marker,1).encode()
    for artist in ('tetsuhige','michiru'):
        for folder in ('artists','worlds'):
            path=folder+'/'+artist+'/index.html'
            marker='</main>'
            content=listing([r for r in rows if r['artistSlug']==artist])+(future if artist=='michiru' else '')
            files[path]=files[path].decode().replace(marker,content+marker,1).encode()
    sm=files['sitemap.xml'].decode()
    files['sitemap.xml']=sm.replace('</urlset>',''.join('  <url><loc>'+SITE+'/'+r+'</loc></url>\n' for r in [*(w['releaseUrl'] for w in additions),NEWS])+'</urlset>').encode()
    ns='{http://www.w3.org/2005/Atom}'
    feed=ET.fromstring(files['feed.xml']);feed.find(ns+'updated').text=STAMP
    entry=ET.Element(ns+'entry')
    for tag,value in dict(id=SITE+'/'+NEWS,title=title,updated=STAMP,summary=intro).items(): ET.SubElement(entry,ns+tag).text=value
    ET.SubElement(entry,ns+'link',{'href':SITE+'/'+NEWS})
    feed.insert(list(feed).index(feed.find(ns+'entry')),entry)
    ET.register_namespace('',ns[1:-1]);files['feed.xml']=ET.tostring(feed,encoding='utf-8',xml_declaration=True)
    assert set(works)-initial=={r['slug'] for r in rows}


def validate(files, source):
    data=json.loads((source/'20261220.json').read_text())
    catalog=json.loads(files[DATA+'releases-catalog.json'])
    works={r['slug']:r for r in catalog['releases']}
    assert len(works)==126, 'Expected 126 distinct works'
    home=files['index.html'].decode(); feature=files['features/index.html'].decode()
    assert all(name in feature for name in ['聖夜に、頑張ったあなたへ。','忘れても、また君に。','ふたつの「いい」。'])
    assert '聖夜に、頑張ったあなたへ。' in home
    for r in data['works']:
        slug=r['slug'];w=works[slug];detail=files[w['releaseUrl']+'index.html'].decode()
        assert w['status']=='published' and r['video'] in detail and r['artwork'] in detail
        if r.get('shorts'): assert r['shorts'] in detail
        if r.get('stream'): assert all(r['stream'][k] in detail for k in ['url','spotify','apple'])
        if r.get('plan'): assert r['plan']['url'] in detail and w['scheduledStreamingRelease']['status']=='scheduled'
        for path in ('index.html','releases/index.html','discography/index.html','schedule/index.html','artists/'+r['artistSlug']+'/index.html','worlds/'+r['artistSlug']+'/index.html',NEWS+'index.html'):
            assert '/'+w['releaseUrl'] in files[path].decode(),path
    assert all(p['status']=='scheduled' for p in catalog['streamingSchedule'] if p['slug'] in ('perfume','ano-hi-no-watashi'))
    assert 'perfume' not in works and '2026-12-21' in home
    assert 'プレミア公開 予定' in files['releases/hontou-no-kotoba/index.html'].decode()
    assert 'プレミア公開 予定' in files['schedule/index.html'].decode()
    print('December 20: 3 unique works, 126 total, archive 001–002, feature 003, separate upcoming streams and prior premiere history verified')
