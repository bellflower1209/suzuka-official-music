"""Fail the final build on broken editorial links, stale media or missing doors."""
import json
import re
from html.parser import HTMLParser
from urllib.parse import urlsplit
from pathlib import Path


class Document(HTMLParser):
    def __init__(self, data):
        super().__init__()
        self.refs = set()
        self.ids = set()
        self.classes = []
        self.h1 = 0
        self.feed(data.decode())
        self.close()

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if 'id' in attrs:
            self.ids.add(attrs['id'])
        self.h1 += int(tag == 'h1')
        self.classes.extend(attrs.get('class', '').split())
        for key in ['src', 'href', 'data-sz-fallback']:
            if attrs.get(key):
                self.refs.add(attrs[key])


def check(files):
    def require(value, problem):
        if not value:
            raise ValueError(problem)

    docs = {path:Document(blob) for path, blob in files.items() if path.endswith('index.html')}
    home = docs['index.html']
    require(home.classes.count('world-card') == 13, 'Incomplete world directory')
    require('sz-lead' in home.classes and 'sz-feature' in home.classes, 'Missing editorial home')
    require('sz-format' in docs['search/index.html'].ids, 'Missing catalog filter')
    old = json.loads((Path(__file__).resolve().parents[1] / 'docs/channel-migration-20261026.json').read_text())
    blocked = {x['previousVideoId'] for x in old['records']}
    checked = set()
    for path, doc in docs.items():
        if '移転' in files[path].decode() and not doc.classes.count('sz-header'):
            continue
        require(doc.classes.count('sz-header') == doc.classes.count('sz-foot') == 1, path)
        if path.startswith('worlds/'):
            require('sz-start' in doc.ids and 'music' in doc.ids and doc.classes.count('sz-track') >= 2, path)
        for ref in doc.refs:
            if ref in checked:
                continue
            checked.add(ref)
            url = urlsplit(ref)
            if url.netloc:
                if 'youtu' in url.netloc:
                    require(not any(vid in ref for vid in blocked), 'Retired playback link on ' + path)
                continue
            if url.path.startswith('/'):
                key = url.path[1:] + ('index.html' if url.path.endswith('/') else '')
                require(key in files, f'{path} links to missing {ref}')
                if key in docs and url.fragment:
                    require(url.fragment in docs[key].ids, f'{path} links to missing {ref}')
    works = [w for w in json.loads(files['assets/data/releases-catalog.json'])['releases'] if w['status'] == 'published']
    for work in works:
        route = work['releaseUrl']
        doc = docs[route + 'index.html']
        require(doc.h1 == 1 and 'sz-record' in doc.classes and 'sz-next' in doc.classes, route)
        choices = files[route + 'index.html'].decode().split('class="sz-block sz-next"', 1)[-1].split('</section>', 1)[0]
        targets = re.findall(r'<a class="sz-track" href="([^"]+)"', choices)
        require(len(targets) == len(set(targets)) == 2 and '/' + route not in targets, 'Check recommendations: ' + route)
        require('/' + route in docs['releases/index.html'].refs, 'Not indexed: ' + route)
        if work.get('lyricsVerified') and work.get('lyricsAvailable'):
            require('/lyrics/' + work['slug'] + '/' in doc.refs, 'Missing lyrics link: ' + route)
    print(f'Official edition: {len(docs)} routes, {len(works)} releases, {len(checked)} distinct references checked')
