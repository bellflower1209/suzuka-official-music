"""Present the approved thirteen-worlds edition over the verified weekly catalog."""
import json
import re
import december_music
from datetime import datetime, timedelta, timezone
from html import escape as esc
from urllib.parse import urlsplit

from verify_public_release import DESCRIPTOR, MANIFEST, ROOT, digest, verify_private_audio

SOURCE = ROOT / 'site-content/official'
MENU = [('/releases/', '音楽を聴く'), ('/#worlds', '13の世界'), ('/features/', '特集'),
        ('/news/', 'お知らせ'), ('/music-production/', '楽曲制作')]
FOOT = [('/about/', 'SUZUKAについて'), ('/about/#official-contact', 'お問い合わせ'),
        ('/artists/', 'アーティスト'), ('/social/', '公式SNS'), ('/line-stickers/', 'LINEスタンプ'),
        ('/about/#analytics-title', 'プライバシー')]
MUSIC = [('/search/', '楽曲検索'), ('/lyrics/', '公式歌詞'), ('/gallery/', 'MV'),
         ('/genres/', 'ジャンル'), ('/rankings/', 'ランキング'), ('/discography/', '年表')]
STORIES = [('/playlists/', 'プレイリスト'), ('/photobooks/', '写真集'), ('/universe/', '物語'),
           ('/wiki/', 'Wiki'), ('https://note.com/1209bellflower', '制作ノート ↗')]


def once(source, old, new):
    if source.count(old) != 1:
        raise ValueError('Expected one template marker: ' + old[:80])
    return source.replace(old, new, 1)


def anchor(url, label, cls=''):
    if not url.startswith(('/', '#')) and urlsplit(url).scheme != 'https':
        raise ValueError('Unexpected destination: ' + url)
    return f'<a class="{cls}" href="{esc(url)}">{esc(label)}</a>'


def links(items):
    return ''.join(anchor(*item) for item in items)


def header():
    nav = links(MENU)
    return ('<header class="sz-header"><a class="sz-mark" href="/">SUZUKA</a>'
            f'<nav aria-label="メイン">{nav}</nav><a class="sz-search" href="/search/">検索</a>'
            '<details class="sz-menu"><summary>メニュー</summary>'
            f'<nav aria-label="モバイル">{nav}</nav></details></header>')


def section(title, kicker, body, name=''):
    return (f'<section class="sz-block {name}"><span class="sz-over">{esc(kicker)}</span>'
            f'<h2>{esc(title)}</h2>{body}</section>')


def artwork(work, eager=False):
    url = work['coverImage']
    if not url.startswith('https://'):
        url = '/' + url.lstrip('/')
    loading = 'eager' if eager else 'lazy'
    slug = work['artistSlug']
    fallback = ('/assets/baba-nova/landscape-768.webp' if slug == 'baba-nova'
                else '/assets/cinema/' + ('hero' if slug == 'suzuka' else slug) + '-768.webp')
    return (f'<img class="sz-art" data-sz-fallback="{fallback}" loading="{loading}" decoding="async" '
            f'src="{esc(url)}" alt="{esc(work.get("coverAlt") or work["title"])}">')


def lyrics(work):
    if all(work.get(k) for k in ('lyricsVerified', 'lyricsAvailable', 'lyricsVerifiedAt', 'lyricsText')):
        return '/lyrics/' + work['slug'] + '/'


def destinations(work, videos):
    """Only use live catalog links or separately documented official audio."""
    video = work.get('youtubeUrl')
    if video:
        yield video, work.get('videoCtaLabel') or work.get('videoButtonLabel') or '公式動画を見る'
    elif work['slug'] in videos:
        yield videos[work['slug']], '公式音源を聴く'
    stream = work.get('scheduledStreamingRelease') or {}
    if stream.get('status') != 'published':
        stream = work.get('streamingRelease') or {}
    if stream.get('linkcoreUrl') and stream.get('status', 'published') == 'published':
        yield stream['linkcoreUrl'], '配信サービスで聴く'
    if work.get('shortsUrl'):
        yield work['shortsUrl'], 'Shortsを見る'
    if lyrics(work):
        yield lyrics(work), '公式歌詞を読む'


def detail(work):
    return '/' + work['releaseUrl']


def song(work, caption='', note=''):
    return (f'<a class="sz-track" href="{detail(work)}">{artwork(work)}'
            f'<span><small>{esc(caption)}</small><strong>{esc(work["title"])}</strong>'
            f'<span>{esc(work["artist"])}</span><em>{esc(note)}</em></span></a>')


def shelf(cards):
    return '<div class="sz-shelf">' + ''.join(cards) + '</div>'


def feature(edition, works, worlds):
    feature = edition['feature']
    songs = []
    for slug, copy in feature['songs']:
        work = works[slug]
        name = worlds[work['artistSlug']]['label']
        songs.append(song(work, name, copy))
    return section(feature['title'], 'SPECIAL FEATURE   /   ' + feature['number'],
                   '<p>' + esc(feature['intro']) + '</p>' + shelf(songs)
                   + ''.join('<p>' + esc(line) + '</p>' for line in feature.get('outro', []))
                   + '<div class="sz-links">' + links(feature.get('listen', STORIES)) + '</div>', 'sz-feature')


def moods(edition, works, compact=False):
    rows = []
    choices = edition['moods']
    if compact:
        choices = [choices[i] for i in (0, 3, 6)]
    for label, *slugs in choices:
        rows.append('<details name="moods"><summary>' + esc(label) + '</summary>'
                    + shelf(song(works[s]) for s in slugs) + '</details>')
    if compact:
        rows.append('<div class="sz-links">' + anchor('/features/#moods', 'すべての気分から探す →') + '</div>')
    return '<div id="moods">' + section('今日は、どんな気分？', 'MUSIC BY MOOD', ''.join(rows), 'sz-moods') + '</div>'


def next_event(catalog, date):
    future = []
    for item in catalog['streamingSchedule'] + catalog['videoPremieres']:
        stamp = item.get('scheduledAt') or item['releaseDate']
        if stamp[:10] >= date and item['status'] in ('upcoming', 'scheduled'):
            label = f'{stamp[:10]}　{item["artist"]}「{item["title"]}」 {item["kind"]}予定'
            future.append((stamp, anchor(item['url'], label)))
    if not future:
        return ''
    stamp, item = min(future)
    expires = datetime.fromisoformat(stamp)
    if len(stamp) == 10:
        expires = (expires + timedelta(days=1)).replace(tzinfo=timezone(timedelta(hours=9)))
    return f'<p data-sz-until="{esc(expires.isoformat())}">{item}</p>'


def home(text, data, works, edition, worlds, actions, weekly):
    pick = works[edition['pick']]
    primary = edition['feature']['listen'][0][0]
    if not primary.startswith('https://') or '/shorts/' in primary:
        raise ValueError('Pick requires a playable full-length destination')
    hero = ('<div class="hero-copy sz-lead"><p class="sz-over">SUZUKA　 /　 CINEMATIC UNIVERSE</p>'
            '<h1 id="hero-title">音楽が導く、<br>十三の世界。</h1>'
            '<p>13組の架空のアーティストが歌う、<br>オリジナルAI音楽レーベル、SUZUKA。</p>'
            '<div class="sz-actions">' + anchor(primary, '今週の一曲を聴く　↗', 'sz-primary')
            + anchor('#worlds', '13の世界を巡る　↓') + '</div>'
            + anchor(detail(pick), f'{pick["artist"]}「{pick["title"]}」', 'sz-credit') + '</div>')
    a, b = text.index('<div class="hero-copy">'), text.index('<div class="hero-coordinate"')
    text = text[:a] + hero + text[b:]
    # Keep the original explorer and scene templates intact for protected audio and keyboard navigation.
    start, end = text.index('<section class="growth-section" id="listen"'), text.index('</main>')
    parts = re.findall(r'<section .*?</section>', text[start:end], re.S)
    def block(marker):
        matches = [item for item in parts if marker in item.split('>', 1)[0]]
        if len(matches) != 1:
            raise ValueError('Missing landing section: ' + marker)
        return matches[0]
    cards = block('id="worlds"')
    for slug, caption in edition['doors'].items():
        start_card = cards.index('href="/worlds/' + slug + '/"')
        i, j = cards.index('<p>', start_card), cards.index('</p>', start_card)
        cards = cards[:i+3] + esc(caption) + cards[j:]
    cards = cards.replace('すべての世界へ、ここから。', anchor('#explore', '扉を一つずつ巡る　↓'))
    new = section('新着の音楽', 'NEW MUSIC', shelf(weekly)
                  + next_event(data, edition['date'])
                  + '<div class="sz-links">' + links([('/releases/', '全作品を聴く →'),
                    ('/schedule/', '公開スケジュール →')]) + '</div>')
    news = re.findall(r'<article>.*?</article>', block('official-news-title'), re.S)
    news = section('お知らせ', 'NEWS', '<div class="sz-news">' + ''.join(news[:3])
                   + '</div>' + anchor('/news/', 'お知らせ一覧 →'))
    archive = ('<details class="sz-archive"><summary>配信作品とこれまでの選曲</summary>'
               + block('id="listen"') + block('growth-featured') + block('additional-artists-title')
               + block('id="latest-releases"') + '</details>')
    content = (new + moods(edition, works, compact=True) + cards + block('id="explore"')
               + feature(edition, works, worlds) + '<div id="official-news-title">' + news + '</div>'
               + block('mp-home-link') + archive + '<div id="line-stickers" class="sz-links">'
               + anchor('/line-stickers/', '公式LINEスタンプ →') + '</div>')
    return text[:start] + content + text[end:]


def world_page(text, world, picks, actions):
    intro = picks[0]
    primary = actions[intro['slug']][0][0]
    i = text.index('<a class="primary-link" href="#music"')
    end = text.index('</a>', i) + 4
    routes = [(primary, '最初の一曲を聴く ↗'), ('#sz-start', 'おすすめ'), ('#music', '全作品'),
              ('/artists/' + world['slug'] + '/', 'プロフィール')]
    text = text[:i] + '<div class="sz-actions">' + links(routes) + '</div>' + text[end:]
    rollout = section('まずはこの曲から', 'START HERE',
                      shelf(song(w, '最初の一曲' if j == 0 else 'おすすめ') for j, w in enumerate(picks))
                      + '<div class="sz-links">' + links([
                          ('/search/?artist=' + world['slug'], '新着順で聴く'),
                          ('/search/?artist=' + world['slug'] + '&format=lyrics', '歌詞を探す'),
                          ('/photobooks/', '公式写真集')]) + '</div>')
    marker = '<section class="artist-story"'
    return once(text, marker, '<div id="sz-start">' + rollout + '</div>' + marker)


def release_page(work, works, worlds, actions, edition):
    slug, artist = work['slug'], work['artistSlug']
    world = worlds.get(artist)
    label = anchor('/' + world['route'], work['artist'] + '　/　' + world['label']) if world else anchor('/', 'SUZUKA')
    buttons = actions[slug]
    if not buttons:
        channel = work.get('videoMigration', {}).get('officialChannelUrl')
        buttons = [(channel, '公式チャンネルへ ↗')] if channel else [('/releases/', '全作品を探す')]
    lead = ('<section class="sz-record">' + artwork(work, True)
            + '<div><span class="sz-over">' + label + '</span><h1>' + esc(work['title'])
            + '</h1><div class="sz-actions">' + links(buttons) + '</div></div></section>')
    def playable(x):
        return any(url.startswith('https://') and '/shorts/' not in url for url, _ in actions[x['slug']])
    same = [x for x in works.values() if x['artistSlug'] == artist and x['slug'] != slug and playable(x)]
    titles = [s for s, _ in edition['feature']['songs']]
    related = [s for s in titles if s != slug] if slug in titles else []
    reason = '特集　' + edition['feature']['title']
    if not related:
        for mood, *songs in edition['moods']:
            if slug in songs:
                related = [s for s in songs if works[s]['artistSlug'] != artist]
                if related:
                    reason = mood
                    break
    if not related:
        candidates = [w for w in works.values() if w['artistSlug'] != artist and w['artistSlug'] in worlds
                      and playable(w) and not set(w.get('artistSlugs', [])) & set(work.get('artistSlugs', []))]
        def overlap(w):
            return [v for k in ('themes', 'genres') for v in w.get(k, []) if v in work.get(k, [])]
        best = max(candidates, key=lambda w: (w['slug'] in work.get('relatedReleases', []), len(overlap(w))))
        related = [best['slug']]
        reason = (overlap(best) or [edition['doors'][best['artistSlug']]])[0]
    if same:
        cards = [song(same[0], '同じアーティストから')]
    else:
        # Label-wide tracks may be the sole release under their credit.
        featured = next(x for x in dict.fromkeys([edition['pick'], *titles, *works])
                        if x != slug and works[x]['artistSlug'] != works[related[0]]['artistSlug']
                        and playable(works[x]))
        cards = [song(works[featured], 'おすすめの一曲')]
    cards.append(song(works[related[0]], '別の世界へ', reason))
    return lead, section('次に聴くなら', 'NEXT TRACK', shelf(cards), 'sz-next')


def enhance_audio(script):
    # One player persists across world transitions. Bind controls on every mount.
    script = once(script, """let audioWanted = true;
  try { audioWanted = sessionStorage.getItem(audioPreferenceKey) !== 'off'; } catch { /* Optional storage. */ }""",
                  'let audioWanted = false, volume = .32;')
    script = once(script, 'player.volume = .32;', 'player.volume = volume;')
    return once(script, "const journeyKey = 'suzuka-v6-journey-v1';", """const level = document.querySelector('[data-sz-volume]');
    if (level) {
      level.hidden = false;
      level.value = Math.round(volume * 100);
      listen(level, 'input', () => {
        volume = Number(level.value) / 100;
        if (player) player.volume = volume;
      });
    }
    const journeyKey = 'suzuka-v6-journey-v1';""")


def enhance_search(script):
    # Keep native URL state, sorting, text/lyrics and all existing catalog filters.
    script = once(script, 'const q=form.elements.q,', 'const format=form.elements.format, q=form.elements.q,')
    script = once(script, 'q.value=params.get("q")', 'format.value=params.get("format")||""; q.value=params.get("q")')
    script = once(script, 'q.value=p.get("q")', 'format.value=p.get("format")||"";q.value=p.get("q")')
    script = once(script, 'if(q.value)next.set', 'if(format.value)next.set("format",format.value);if(q.value)next.set')
    script = once(script, 'let items=published.filter(i=>', '''const accepts = i => {
        if (format.value === "lyrics") return i.lyricsVerified && i.lyricsAvailable && i.lyricsText && i.lyricsVerifiedAt;
        if (format.value === "mv") return i.youtubeUrl && /\\bMV\\b|公式MV/i.test([i.videoLabel,i.videoCtaLabel].join(" "));
        if (format.value === "shorts") return i.shortsUrl;
        if (format.value === "stream") return (i.streamingRelease?.linkcoreUrl && (!i.streamingRelease.status || i.streamingRelease.status === "published"))
          || (i.scheduledStreamingRelease?.linkcoreUrl && i.scheduledStreamingRelease.status === "published");
        return true;
      };
      let items=published.filter(i=>accepts(i)&&''')
    script = once(script, 'i.artistSlugs.includes(artist.value)', '(i.artistSlug===artist.value||i.artistSlugs.includes(artist.value))')
    script = once(script, '${link(item.releaseUrl)}">作品ページ</a>',
                  '${link(item.releaseUrl)}">作品ページ</a>${item.lyricsVerified && item.lyricsAvailable && item.lyricsVerifiedAt && item.lyricsText ? `<a href="${link("lyrics/"+item.slug+"/")}">公式歌詞</a>` : ""}')
    return script.replace('.replaceAll("-",".")', '.split("-").join(".")').replace('next.size?', 'next.toString()?')


def render(files):
    edition = json.loads((SOURCE / 'edition.json').read_text())
    december_music.apply(files, SOURCE)
    data = json.loads(files['assets/data/releases-catalog.json'])
    works = {w['slug']: w for w in sorted(data['releases'], key=lambda w: w['releaseDate'], reverse=True)
             if w['status'] == 'published'}
    cfg = re.search(r'id="v6-config">(.*?)</script>', files['index.html'].decode(), re.S)
    worlds = {w['slug']: w for w in json.loads(cfg[1])['worlds']}
    if list(worlds) != list(edition['doors']) or len(worlds) != 13:
        raise ValueError('Door order differs from the approved world configuration')
    events, videos = [], {}
    for path in sorted(files):
        if re.fullmatch(r'assets/data/official-activity-\d{8}\.json', path):
            activity = json.loads(files[path])
            for v in activity['videos']:
                if v['slug'] in works:
                    events.append((v['publishedAt'], v['slug'], v['kind']))
                    if v['kind'] in ('公式音源', '公式フル音源'):
                        videos[v['slug']] = v['url']
            for item in activity.get('streams', []):
                if item['slug'] in works:
                    events.append((item['date'], item['slug'], '配信'))
    recent = {}
    for stamp, slug, kind in sorted(events, reverse=True):
        recent.setdefault(slug, (works[slug], stamp[:10].replace('-', '.') + '　' + kind))
    announcements = {r['slug']:r for r in json.loads(files['assets/data/official-activity-20261213.json'])['streams']}
    weekly = []
    for slug in edition['newMusic']:
        if slug in recent:
            weekly.append(song(*recent[slug]))
        else:
            r = announcements[slug]
            weekly.append(f'<a class="sz-track" href="{esc(r["url"])}"><span style="grid-column:1/-1">'
                          f'<small>{r["date"].replace("-", ".")}　配信</small><strong>{esc(r["title"])}</strong>'
                          f'<span>{esc(r["artist"])}</span><em>配信サービスで聴く ↗</em></span></a>')
    actions = {slug: list(destinations(work, videos)) for slug, work in works.items()}
    rooms = {}
    for slug, world in worlds.items():
        entries = [work for work in works.values() if work['artistSlug'] == slug and actions[work['slug']]]
        first = works[world['music']['releaseId']]
        if not actions[first['slug']] or first['artistSlug'] != slug:
            raise ValueError('Check featured recording: ' + slug)
        rooms[slug] = [first] + [work for work in entries if work != first][:2]
    for asset in ['official.css', 'official.js']:
        files['assets/' + asset] = (SOURCE / asset).read_bytes()
    for asset, transform in [('cinematic-universe-v6.js', enhance_audio), ('explore.js', enhance_search)]:
        key = 'assets/' + asset
        files[key] = transform(files[key].decode()).encode()
    gate = 'assets/celestial-gate.js'
    files[gate] = files[gate].replace(b'audioContext ||= new Context()', b'audioContext = audioContext || new Context()')
    extra = ('<link rel="stylesheet" href="/assets/official.css?v=' + digest(files['assets/official.css'])[:10]
             + '"><script defer src="/assets/official.js?v=' + digest(files['assets/official.js'])[:10] + '"></script>')
    news = re.search(r'<div class="growth-news"><article>.*?href="(/news/[^"]+)"', files['index.html'].decode(), re.S)
    manifest = json.loads(files[MANIFEST])
    for route in sorted(files):
        if not route.endswith('index.html'):
            continue
        text = files[route].decode()
        if '<header class="site-header' not in text:
            if '移転' not in text:
                raise ValueError('Missing header: ' + route)
            continue
        text = once(text, '</head>', extra + '</head>')
        for name in ('cinematic-universe-v6.js', 'explore.js', 'celestial-gate.js'):
            text = text.replace('assets/' + name + '"', 'assets/' + name + '?v=' + digest(files['assets/' + name])[:10] + '"')
        # Retain the release identity and the separate channel migration history.
        # An official audio link does not confirm a full MV.
        def audio_notice(match):
            url = videos.get(match[1])
            if not url:
                return match[0]
            return anchor(url, '公式音源を聴く ↗')
        text = re.sub(r'<span data-migration-replaces-link="([a-z0-9-]+)"><span [^>]*>[^<]*</span><a [^>]*>[^<]*</a></span>',
                      audio_notice, text)
        text = re.sub(r'<header class="site-header[^"]*">.*?</header>', header(), text, count=1, flags=re.S)
        # The legacy generator appends material after its footer. Keep all of it
        # accessible but place the final shared navigation after the last section.
        text = once(text, '</body>', '<div class="sz-foot"><nav aria-label="レーベル情報">'
                    + links(FOOT) + '</nav><p>SUZUKAはAIを活用する音楽レーベルです。所属アーティストと登場人物は架空です。</p></div></body>')
        text = text.replace('映像サムネイル・正式ジャケット確認待ち', '映像サムネイル')
        text = re.sub(r'<p>[^<]*recommendationWeight[^<]*</p>', '', text)
        if route in manifest['v6Routes']:
            text = once(text, '音声ONを希望しています。ブラウザーが許可する場合に音楽を開始します。', '音声はOFFです')
            text = once(text, 'aria-describedby="audio-status" hidden>音声 ON希望</button>',
                        'aria-describedby="audio-status" hidden>音声 OFF</button>'
                        '<input hidden type="range" min="0" max="100" value="32" aria-label="音量" data-sz-volume>')
            text = once(text, 'data-audio aria-pressed="true" aria-describedby=', 'data-audio aria-pressed="false" aria-describedby=')
        if route == 'index.html':
            text = home(text, data, works, edition, worlds, actions, weekly)
        elif route.startswith('worlds/'):
            slug = route.split('/')[1]
            text = world_page(text, worlds[slug], rooms[slug], actions)
        elif route == 'features/index.html':
            marker = '<section class="explorer-hero">'
            archive = ''.join(feature({'feature': past}, works, worlds) for past in edition['archive'])
            text = once(text, marker, feature(edition, works, worlds) + moods(edition, works) + archive + marker)
        elif route == 'search/index.html':
            text = once(text, '<h1>SEARCH</h1>', '<h1>音楽を探す</h1><div class="sz-links">' + links(MUSIC[1:]) + '</div>')
            text = text.replace('曲名・キーワード（AI補完）', '曲名・アーティスト・歌詞の一節')
            text = once(text, 'data-search-form role="search">', 'data-search-form role="search">'
                        '<div class="explore-field"><label for="sz-format">聴き方・読み方</label>'
                        '<select id="sz-format" name="format"><option value="">すべて</option>'
                        '<option value="stream">配信</option><option value="mv">MV</option>'
                        '<option value="shorts">Shorts</option><option value="lyrics">歌詞</option></select></div>')
        elif route == 'releases/index.html':
            directory = ('<section class="sz-block sz-directory"><span class="sz-over">MUSIC　 /　 SUZUKA</span>'
                         '<h1>音楽を聴く</h1><form action="/search/" role="search">'
                         '<input name="q" placeholder="曲名、歌詞の一節、アーティスト" aria-label="楽曲検索" type="search">'
                         '<button type="submit">検索</button></form><div class="sz-links">' + links(MUSIC[1:]) + '</div>'
                         + shelf(song(work, work['releaseDate'].replace('-', '.')) for work in works.values()) + '</section>')
            marker = '<section class="streaming-release"'
            text = once(text, marker, directory + '<details class="sz-archive"><summary>これまでのリリース情報</summary>' + marker)
            text = once(text, '<footer ', '</details><footer ')
            text = text.replace('<h1>Releases</h1>', '<h2>Releases</h2>')
        elif route.startswith('releases/'):
            work = works[route.split('/')[1]]
            lead, following = release_page(work, works, worlds, actions, edition)
            text = re.sub(r'<section class="v11-next-listen"[^>]*>.*?</section>', '', text, flags=re.S)
            text = re.sub(r'<h1(\b[^>]*)>(.*?)</h1>', r'<h2\1>\2</h2>', text, count=1, flags=re.S)
            marker = '</header>' if text.index('<main') < text.index('<header') else '<main id="main">'
            text = once(text, marker, marker + lead)
            marker = '<div class="sz-foot">'
            text = once(text, marker, following + marker)
        elif route.startswith('artists/') and route.split('/')[1] in worlds:
            world = worlds[route.split('/')[1]]
            promo = anchor('/' + world['route'], world['label'] + 'へ　／　おすすめと全作品 →')
            text = text.replace('</header>', '</header><div class="sz-links">' + promo + '</div>', 1)
        elif route == 'news/index.html':
            text = text.replace('</header>', '</header><div class="sz-links">' + links([
                (news[1] if news else '/releases/', '新着情報'), ('/schedule/', '公開スケジュール →')]) + '</div>', 1)
        files[route] = text.encode()
    december_music.validate(files, SOURCE)
    manifest['officialEdition'] = {'date':edition['date'], 'pick':edition['pick'], 'works':len(works)}
    manifest['files'] = {k:digest(v) for k,v in sorted(files.items()) if k != MANIFEST}
    files[MANIFEST] = (json.dumps(manifest, ensure_ascii=False, indent=2) + '\n').encode()
    verify_private_audio(json.loads((ROOT / DESCRIPTOR).read_text()), files, manifest['v6Routes'])
    return files
