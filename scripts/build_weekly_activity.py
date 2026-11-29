"""Apply the reviewed weekly activity to the preceding production artifact."""
import json
import re
from collections import defaultdict
from datetime import datetime
import xml.etree.ElementTree as ET

from build_official_sync_package import section
from build_v6_growth_preview import SITE, e, encoded, link, music_section, page
from verify_public_release import MANIFEST, ROOT, digest

SOURCE = ROOT / 'site-content/activity-20261129'
NEWS_ROUTE = 'news/official-activity-20261129/'
NEWS_TITLE = 'SUZUKA 11月29日｜公式音源・Shortsと公開予定'


def render(files, activity_section):
    activity = json.loads((SOURCE / 'activity.json').read_text())
    checked = activity['verifiedOn']
    updated = checked + 'T00:00:00+09:00'
    videos = defaultdict(list)
    clips = []
    for video in activity['videos']:
        if video['slug'] == 'official-commercial':
            clips.append(video)
        else:
            videos[video['slug']].append(video)
    schedules = defaultdict(list)
    for item in activity['premieres'] + activity['scheduled']:
        schedules[item['slug']].append(item)

    def load(name):
        return json.loads(files['assets/data/' + name + '.json'])

    def save(name, data):
        files['assets/data/' + name + '.json'] = encoded(data)

    def insert(route, marker, block):
        text = files[route].decode()
        if marker not in text:
            raise ValueError(f'{route}: missing {marker}')
        files[route] = text.replace(marker, block + marker, 1).encode()

    def date_label(stamp):
        if len(stamp) == 10:
            return stamp
        date = datetime.fromisoformat(stamp)
        return date.strftime('%Y-%m-%d %H:%M:%S（JST）')

    def info(kind, stamp, url, state):
        return '<li>' + e(date_label(stamp) + ' ' + kind + ' ' + state) + ' ' + link(url, kind + 'を見る', cls='growth-text-link') + '</li>'

    def scheduled_info(item):
        label = f'{item["artist"]}「{item["title"]}」 {item["kind"]}'
        return info(label, item.get('scheduledAt') or item['releaseDate'], item['url'], '予定')

    cms = load('creator-cms')
    catalog = load('releases-catalog')
    links = load('release-links')
    search = load('search-v31')
    snapshots = cms['youtubeSnapshot']['shortVideos']
    registered = {x['videoId'] for x in snapshots}
    works = {r['slug']: r for r in cms['releases']}
    artists = {a['slug'] for a in cms['artists']}
    initial_slugs = set(works)
    changes = []
    for slug, events in videos.items():
        work_events = sorted(events, key=lambda x: x['publishedAt'], reverse=True)
        latest = work_events[0]
        first_full = next((v for v in work_events if '/shorts/' not in v['url']), None)
        route = f'releases/{slug}/'
        if slug not in works:
            if not first_full:
                raise ValueError(f'{slug}: missing published primary video')
            artist = latest['artistSlug']
            title = latest['title']
            cover = f"https://i.ytimg.com/vi/{first_full['videoId']}/hqdefault.jpg"
            description = f'{latest["artist"]}「{title}」の公式動画と公開情報。'
            r = dict(slug=slug, id=slug, artistSlug=artist, artist=latest['artist'], artistSlugs=[artist] if artist in artists else [],
                     artistType='Person' if artist in artists else 'Organization', title=title, displayTitle=title,
                     description=description, status='published', releaseType='single', releaseYear=int(first_full['publishedAt'][:4]),
                     releaseDate=first_full['publishedAt'][:10], publishedAt=first_full['publishedAt'], releaseUrl=route,
                     coverImage=cover, coverAlt=f'{latest["artist"]}「{title}」公式YouTubeサムネイル',
                     imageRole='official-youtube-thumbnail', artworkStatus='pending-formal-jacket', lyricsAvailable=False,
                     lyricsVerified=False, tags=[title,latest['artist']], genres=[], themes=[], relatedReleases=[])
            cms['releases'].append(r)
            works[slug] = r
            url = SITE + '/' + route
            entity = SITE + (f'/artists/{artist}/#artist' if artist in artists else '/#organization')
            details = ('<section class="growth-section growth-release"><h1>' + e(title) + '</h1><p>' + e(r['artist']) +
                       '</p><img src="' + e(cover) + '" width="480" height="360" alt="' + e(r['coverAlt']) + '"></section>')
            files[route+'index.html'] = page(title+'｜'+r['artist'], description, route, details, files, image=cover,
                                            graph={'@type':'MusicRecording', '@id':url+'#recording','name':title,
                                                   'url':url,'byArtist':{'@id':entity},'image':cover,'datePublished':r['publishedAt']})
            search['documents'].append(dict(type='Release',contentType='release',title=title,description=description,url=route,keywords=r['tags']))
        r = works[slug]
        if first_full and not r.get('youtubeUrl'):
            r.update(youtubeUrl=first_full['url'], videoPublishedAt=first_full['publishedAt'], duration=first_full['seconds'],
                     videoCtaLabel=first_full['kind']+'を見る', officialSource=first_full['url'])
            if r.get('videoMigration', {}).get('status') == 'in-progress':
                r['videoMigration'] = {**r['videoMigration'], 'status':'completed', 'currentUrl':first_full['url'],
                                       'currentVideoId':first_full['videoId'], 'verifiedOn':checked}
        r['latestVerifiedVideoAt'] = latest['publishedAt']
        for v in work_events:
            if '/shorts/' not in v['url']:
                versions = r.setdefault('videoVersions', [])
                if v['url'] not in {x['youtubeUrl'] for x in versions}:
                    versions.append(dict(youtubeUrl=v['url'], label=v['kind'], publishedAt=v['publishedAt'],
                                         duration=v['seconds'],channelId=v['channelId'],verifiedOn=checked))
                continue
            shorts = r.setdefault('relatedShorts', [])
            if v['url'] not in shorts:
                shorts.append(v['url'])
            if not r.get('shortsUrl'):
                r['shortsUrl'] = v['url']
            if v['videoId'] in registered:
                raise ValueError('Duplicate new Shorts ID: '+v['videoId'])
            registered.add(v['videoId'])
            snapshots.append(dict(videoId=v['videoId'],title=r['title'],artist=r['artist'],artistSlug=r['artistSlug'],
                                  publishedAt=v['publishedAt'],duration=v['seconds'],youtubeUrl=v['url'],relatedRelease=slug,
                                  contentType='short',status='published',thumbnail=f"https://i.ytimg.com/vi/{v['videoId']}/hqdefault.jpg",
                                  officialChannelId=v['channelId'],verifiedOn=checked))
        changes.append(r)
        body = ''.join(info(v['kind'],v['publishedAt'],v['url'],'公開') for v in work_events)
        body += ''.join(scheduled_info(v) for v in schedules.get(slug, []))
        insert(route+'index.html','</main>','<section class="growth-section"><h2>公式動画・公開予定</h2><ul>'+body+'</ul></section>')

    for item in activity['scheduled']:
        r = works.get(item['slug'])
        if r is None:
            continue
        r['scheduledStreamingRelease'] = dict(status='scheduled',releaseDate=item['releaseDate'],linkcoreUrl=item['url'],
                                               timezone='Asia/Tokyo',verifiedOn=checked,officialStreamingTitle=item['title'],
                                               artworkSource=item['artwork'])
    # A published work can have a future store release or a future video version.
    # Keep these dates on their media-specific records, outside the upcoming-work list.
    cms['upcoming'] = [r for r in cms['upcoming']
                       if r.get('dateType') != 'scheduled-streaming' or r['slug'] not in works]
    cms['streamingSchedule'] = activity['scheduled']
    cms['videoPremieres'] = activity['premieres']
    cms['updatedAt'] = updated
    cms['youtubeSnapshot']['registeredShortsCount'] = len(snapshots)
    description = '新しい公式音源・Shortsと、YouTubeプレミア公開・配信予定をお知らせします。'
    cms['news'].insert(0,dict(slug=NEWS_ROUTE.split('/')[1],title=NEWS_TITLE,publishedAt=updated,
                              description=description,status='published',homeFeatured=True,siteAnnouncement=True))
    save('creator-cms',cms)
    save('upcoming-releases',dict(updatedAt=updated,releases=cms['upcoming'],streamingSchedule=activity['scheduled'],
                                  videoPremieres=activity['premieres']))
    catalog['releases'] = [{**r,**works[r['slug']]} if r['slug'] in videos else r for r in catalog['releases']]
    catalog['releases'].extend(r for r in changes if r['slug'] not in initial_slugs)
    catalog.update(updatedAt=updated,upcoming=cms['upcoming'],streamingSchedule=activity['scheduled'],
                   videoPremieres=activity['premieres'])
    save('releases-catalog',catalog)
    link_records = {r['slug']:r for r in links['releases']}
    for r in changes:
        slug = r['slug']
        if slug not in link_records:
            link_records[slug] = dict(slug=slug,title=r['title'],artist=r['artist'],artistSlug=r['artistSlug'],
                                      releasePage=r['releaseUrl'],status='published',playerEnabled=False,image=r['coverImage'])
        link_records[slug].update(youtubeUrl=r.get('youtubeUrl',''),shortsUrl=r.get('shortsUrl',''))
    links.update(updatedAt=updated,releases=sorted(link_records.values(),key=lambda x:x['slug']))
    save('release-links',links)
    search['documents'].append(dict(type='News',contentType='news',title=NEWS_TITLE,description=description,url=NEWS_ROUTE,
                                    keywords=['SUZUKA','公式音源','Shorts','公開予定']))
    search['updatedAt'] = updated
    save('search-v31',search)
    save('official-activity-20261129',activity)

    schedule = sorted(activity['premieres'] + activity['scheduled'], key=lambda item:item.get('scheduledAt') or item['releaseDate'])
    plan = '<section class="growth-section"><h2>プレミア公開・配信予定（JST）</h2><ul>' + ''.join(scheduled_info(x) for x in schedule) + '</ul></section>'
    rows = [(v['publishedAt'],f'{v["artist"]}「{v["title"]}」 {v["kind"]}',v['url']) for v in activity['videos'] if v not in clips]
    news_body = '<section class="growth-section"><h1>'+e(NEWS_TITLE)+'</h1><p>'+e(checked)+' 確認</p></section>' + plan
    news_body += activity_section('公式動画・Shorts', rows)
    news_body += activity_section('公式CM', [(v['publishedAt'],v['title'],v['url']) for v in clips])
    news_body += activity_section('公式note', [(n['publishedAt'],n['title'],n['url']) for n in activity['notes']])
    files[NEWS_ROUTE+'index.html'] = page(NEWS_TITLE,description,NEWS_ROUTE,news_body,files)
    news_card = '<article><time datetime="'+checked+'">'+checked+'</time><h3>'+link('/'+NEWS_ROUTE,NEWS_TITLE)+'</h3></article>'
    for route in ('index.html','news/index.html'):
        text = files[route].decode()
        marker = '<div class="growth-news">'
        files[route] = text.replace(marker,marker+news_card,1).encode()
    schedule_page = files['schedule/index.html'].decode()
    schedule_page, replaced = re.subn(r'<section class="growth-section"><h2>12月9日 配信予定</h2>.*?</section>',
                                      lambda _: plan, schedule_page, count=1, flags=re.S)
    if replaced != 1:
        raise ValueError('Expected the previous streaming announcement on the schedule page')
    files['schedule/index.html'] = schedule_page.encode()
    sources = json.loads((ROOT / 'site-content/v6-growth/verified-sources.json').read_text())
    changes.sort(key=lambda r:r['latestVerifiedVideoAt'],reverse=True)
    new_works = [r for r in changes if r['slug'] not in initial_slugs]
    cards = []
    for r in changes:
        newest = max(videos[r['slug']], key=lambda v:v['publishedAt'])
        cards.append({**r, 'releaseDate':newest['publishedAt'][:10],
                      'youtubeUrl':newest['url'], 'videoCtaLabel':newest['kind']+'を見る',
                      'publicationEvidenceType':'official-youtube'})
    home = files['index.html'].decode()
    files['index.html'] = section(home,'id="latest-releases"',music_section('NEW RELEASE','最近の公開・追加動画',
                                    cards[:6],sources,files,section_id='latest-releases')).encode()
    for route,marker in [('releases/index.html','<section class="section music-section release-directory"'),
                         ('discography/index.html','<section class="explore-shell"')]:
        insert(route,marker,music_section('11月の新着・追加動画','11月29日更新',cards,sources,files))
    insert('gallery/index.html','</main>',activity_section('最近の公式動画・Shorts',rows))
    scheduled_artists = {r['artistSlug'] for r in schedule}
    for artist in sorted({r['artistSlug'] for r in changes} | scheduled_artists):
        if artist not in artists:
            continue
        new_for_artist = [r for r in new_works if r['artistSlug']==artist]
        artist_rows = [(v['publishedAt'],v['title']+' '+v['kind'],v['url'])
                       for v in activity['videos'] if v['artistSlug']==artist]
        body = activity_section('最近の公式動画',artist_rows)
        if new_for_artist:
            body += music_section('新着作品','11月29日更新',new_for_artist,sources,files)
        artist_schedule = [r for r in schedule if r['artistSlug']==artist]
        if artist_schedule:
            body += '<section class="growth-section"><h2>公開予定</h2><ul>'+''.join(scheduled_info(r) for r in artist_schedule)+'</ul></section>'
        for route in ('artists/'+artist+'/index.html','worlds/'+artist+'/index.html'):
            insert(route,'</main>',body)
    # Only published work and news pages enter canonical discovery.
    public_routes = [r['releaseUrl'] for r in new_works] + [NEWS_ROUTE]
    sitemap = files['sitemap.xml'].decode()
    files['sitemap.xml'] = sitemap.replace('</urlset>', ''.join(
        '  <url><loc>'+SITE+'/'+route+'</loc></url>\n' for route in public_routes)+'</urlset>').encode()
    atom = '{http://www.w3.org/2005/Atom}'
    feed = ET.fromstring(files['feed.xml'])
    feed.find(atom+'updated').text = updated
    entry = ET.Element(atom+'entry')
    for tag,value in dict(id=SITE+'/'+NEWS_ROUTE,title=NEWS_TITLE,updated=updated,summary=description).items():
        ET.SubElement(entry,atom+tag).text = value
    ET.SubElement(entry,atom+'link',{'href':SITE+'/'+NEWS_ROUTE})
    feed.insert(list(feed).index(feed.find(atom+'entry')),entry)
    ET.register_namespace('',atom[1:-1])
    files['feed.xml'] = ET.tostring(feed,encoding='utf-8',xml_declaration=True)
    for item in activity['premieres']:
        assert item['status'] == 'upcoming' and item['url'] not in files['video-sitemap.xml'].decode()
        if item['slug'] not in works:
            assert f"releases/{item['slug']}/index.html" not in files
    assert not (set(works) & {r['slug'] for r in cms['upcoming']})
    for r in changes:
        detail = files[r['releaseUrl']+'index.html'].decode()
        assert all(v['url'] in detail for v in videos[r['slug']])
    manifest = json.loads(files[MANIFEST])
    manifest['weeklyActivity'] = {'date':checked,'publishedVideos':len(activity['videos']),'newWorks':len(new_works)}
    manifest['files'] = {path:digest(data) for path,data in files.items() if path!=MANIFEST}
    files[MANIFEST] = encoded(manifest)
    return files
