"""Add the separately approved MIA photobook; never include purchased material."""
import json
import re
import xml.etree.ElementTree as ET

from build_v6_growth_preview import SITE, e, encoded, link, page

DATE = '2026-12-20'
STAMP = DATE + 'T11:33:00+09:00'
NEWS = 'news/mia-photobook-20261220/'
DATA = 'assets/data/'
ARTIST = '榎本魅愛'
ARTIST_ROUTE = 'artists/enomoto-mia/'
WORLD = 'worlds/enomoto-mia/'
INDEX = 'photobooks/'
TITLE = '榎本魅愛の新作デジタル写真集『きょうの魅愛は非公開。』'
INTRO = '12月14日20:00（JST）に公式noteで公開された榎本魅愛のデジタル写真集を、12月20日に公式サイトの写真集一覧へ掲載しました。'


def read(source):
    return json.loads((source / '20261220-photobook.json').read_text())


def insert(files, path, marker, block, *, after=True):
    text = files[path].decode()
    if text.count(marker) != 1:
        raise ValueError('Missing or ambiguous photobook marker: ' + path)
    files[path] = text.replace(marker, marker+block if after else block+marker, 1).encode()


def apply(files, source):
    book = read(source)
    slug, title = book['slug'], book['title']
    route = INDEX+slug+'/'
    image, note, desc = book['coverImage'], book['noteUrl'], book['description']
    if route+'index.html' in files or NEWS+'index.html' in files:
        raise ValueError('Duplicate photobook page')
    catalog = json.loads(files[DATA+'photobooks.json'])
    existing = catalog['photobooks']
    assert len(existing) == 4 and sum(b['artistSlug']=='enomoto-mia' for b in existing)==2
    assert not any(b['slug']==slug or b['noteUrl']==note for b in existing)
    catalog['photobooks'] = [book, *existing]
    catalog['updatedAt'] = STAMP
    files[DATA+'photobooks.json'] = encoded(catalog)
    img = ('<img src="'+e(image)+'" alt="'+e(book['coverAlt'])+'" width="'+str(book['coverWidth'])+
           '" height="'+str(book['coverHeight'])+'" loading="lazy" decoding="async">')
    buy = '<a data-note-link href="'+e(note)+'" target="_blank" rel="noopener noreferrer">noteで購入する（300円） ↗</a>'
    detail = '<a href="/'+route+'">写真集詳細</a>'
    attrs = ' data-photobook data-slug="'+e(slug)+'" data-title="'+e(title)+'" data-artist="'+ARTIST+'"'
    def card(kind):
        hub = kind=='photobooks_hub'
        heading = 'h2' if hub else 'h3'
        return ('<article class="v31-photobook-card" data-source-section="'+kind+'"'+attrs+'>'+img+'<div>'
                +('<p>Visual Collection / '+ARTIST+'</p>' if hub else '')
                +'<'+heading+'><a href="/'+route+'">'+e(title)+'</a></'+heading+'>'
                +'<p>'+e(desc)+'</p><time datetime="'+book['publishedAt']+'">2026.12.14</time>'
                +'<div class="explore-actions">'+detail+buy
                +('<a href="/'+ARTIST_ROUTE+'">Artist</a>' if hub else '')+'</div></div></article>')
    insert(files, INDEX+'index.html','<section class="v31-photobook-grid">',card('photobooks_hub'))
    insert(files, ARTIST_ROUTE+'index.html','<h2>Official Photobooks</h2><div class="v31-photobook-grid">',card('artist_photobooks'))
    world = ('<section class="growth-section" aria-label="榎本魅愛の新作写真集"><h2>公式写真集</h2>'
             '<h3>'+e(title)+'</h3><p>'+e(desc)+'</p><p>2026.12.14公開・300円</p>'
             '<div class="growth-actions">'+link('/'+route,'写真集詳細')+link(note,'noteで購入する（300円）')
             +link('/'+INDEX,'写真集一覧')+'</div></section>')
    insert(files, WORLD+'index.html','</main>',world,after=False)
    body = ('<section class="growth-section"><h1>'+e(title)+'</h1>'
            '<article class="v31-photobook-detail" data-source-section="photobook_detail"'+attrs+'>'+img+'<div>'
            '<p>SUZUKA Visual Collection / '+ARTIST+'</p><p>'+e(desc)+'</p>'
            '<dl><dt>公開日（JST）</dt><dd><time datetime="'+book['publishedAt']+'">2026年12月14日 20:00</time></dd>'
            '<dt>販売価格</dt><dd>300円（note）</dd><dt>収録内容</dt><dd>'
            +'<br>'.join(e(s) for s in book['formatDetails'])+'</dd></dl>'
            '<p>掲載画像は公式noteの公開見出し画像です。写真集本編はnoteで購入できます。</p>'
            '<div class="explore-actions">'+buy+'<a href="/'+ARTIST_ROUTE+'">アーティスト</a>'
            '<a href="/'+WORLD+'">魅愛の世界</a><a href="/'+INDEX+'">写真集一覧</a></div></div></article></section>')
    out = page(title,desc,route,body,files,image=image)
    # Use the same photobook component styles as the four existing details.
    out = out.replace(b'</head>',b'<link rel="stylesheet" href="/assets/creator-v31.css"><link rel="stylesheet" href="/assets/explore.css"></head>')
    files[route+'index.html'] = out
    story = ('<section class="sz-block"><time datetime="'+DATE+'">2026.12.20</time><h1>'+e(TITLE)+'</h1>'
             '<p>'+e(INTRO)+'</p><p>'+e(desc)+'</p><p>販売価格：300円（note）</p>'
             '<div class="growth-actions">'+link('/'+route,'写真集詳細')+link(note,'noteで購入する（300円）')+'</div></section>')
    files[NEWS+'index.html']=page(TITLE,INTRO,NEWS,story,files,image=image)
    headline='<article><time datetime="'+DATE+'">'+DATE+'</time><h3>'+link('/'+NEWS,TITLE)+'</h3></article>'
    for path in ('index.html','news/index.html'):
        text=files[path].decode()
        marker='<div class="growth-news">'
        if marker not in text: raise ValueError('Missing news list: '+path)
        files[path]=text.replace(marker,marker+headline,1).encode()
    cms=json.loads(files[DATA+'creator-cms.json'])
    cms['news'].insert(0,dict(slug=NEWS.split('/')[1],title=TITLE,publishedAt=STAMP,description=INTRO,
                              status='published',homeFeatured=True,siteAnnouncement=True))
    cms['updatedAt']=STAMP
    files[DATA+'creator-cms.json']=encoded(cms)
    search=json.loads(files[DATA+'search-v31.json'])
    search['documents'].extend([
        dict(type='Photobook',contentType='photobook',title=title,description=desc,url=route,
             keywords=[ARTIST,'写真集','Digital Photo Book','きょうの魅愛は非公開。']),
        dict(type='News',contentType='news',title=TITLE,description=INTRO,url=NEWS,keywords=[ARTIST,'写真集'])])
    search['updatedAt']=STAMP
    files[DATA+'search-v31.json']=encoded(search)
    sm=files['sitemap.xml'].decode()
    files['sitemap.xml']=sm.replace('</urlset>',''.join('  <url><loc>'+SITE+'/'+r+'</loc></url>\n' for r in (route,NEWS))+'</urlset>').encode()
    ns='{http://www.w3.org/2005/Atom}'
    feed=ET.fromstring(files['feed.xml']); feed.find(ns+'updated').text=STAMP
    entry=ET.Element(ns+'entry')
    for tag,value in dict(id=SITE+'/'+NEWS,title=TITLE,updated=STAMP,summary=INTRO).items():
        ET.SubElement(entry,ns+tag).text=value
    ET.SubElement(entry,ns+'link',{'href':SITE+'/'+NEWS})
    feed.insert(list(feed).index(feed.find(ns+'entry')),entry)
    ET.register_namespace('',ns[1:-1]); files['feed.xml']=ET.tostring(feed,encoding='utf-8',xml_declaration=True)


def validate(files, source):
    book=read(source)
    slug=book['slug']; route=INDEX+slug+'/'
    catalog=json.loads(files[DATA+'photobooks.json'])['photobooks']
    assert len(catalog)==5 and sum(b['artistSlug']=='enomoto-mia' for b in catalog)==3 and catalog[0]==book
    assert len({b['slug'] for b in catalog})==len({b['noteUrl'] for b in catalog})==5
    hub=files[INDEX+'index.html'].decode(); artist=files[ARTIST_ROUTE+'index.html'].decode()
    assert hub.count('class="v31-photobook-card"')==5 and artist.count('class="v31-photobook-card"')==3
    for b in catalog:
        assert b['slug'] in hub and b['noteUrl'] in hub
        assert INDEX+b['slug']+'/index.html' in files
    for path in (INDEX+'index.html',ARTIST_ROUTE+'index.html',WORLD+'index.html',NEWS+'index.html'):
        assert '/'+route in files[path].decode() and book['noteUrl'] in files[path].decode(),path
    detail=files[route+'index.html'].decode()
    assert all(v in detail for v in (book['noteUrl'],book['coverImage'],'300円','2026年12月14日 20:00','53ページ','JPEG 51枚'))
    for path in ('index.html','news/index.html'):
        assert '/'+NEWS in files[path].decode(),path
    assert len(json.loads(files[DATA+'releases-catalog.json'])['releases'])==126
    assert all(SITE+'/'+r in files['sitemap.xml'].decode() for r in (route,NEWS))
    assert all(r in {d['url'] for d in json.loads(files[DATA+'search-v31.json'])['documents']} for r in (route,NEWS))
    print('December 20 photobook: five total, three MIA, original four preserved; public note header, price, original date, detail, artist/world, news/home and indexing verified; 126 music works unchanged')
