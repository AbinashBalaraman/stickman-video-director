"""Check the gallery source and optionally the fully assembled gh-pages checkout.

Overlay docs/site on gh-pages, retaining its guides, thumbnails and showreel.
Copy media/* listed in films from assets/readme by basename. Run this script
with the Pages checkout as its only argument before publishing both branches.
"""
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[2]
SITE = ROOT / 'docs/site'


def check(pages=None):
    documents = {}
    for path in ('index.html', 'thumbnails/index.html', 'guides/index.html'):
        html = documents[path] = (SITE / path).read_text(encoding='utf-8')
        assert html.count('aria-current="page"') == 1, path
        assert 'id="language"' in html and 'function updateNav(' in html, path
        assert not re.search(r'localhost|127\.0\.0\.1|/Users/|file://|previewQuery|previewOptions', html)
        for schema in re.findall(r'<script type="application/ld\+json">(.*?)</script>', html, re.S):
            json.loads(schema)
        if pages:
            for ref in re.findall(r'(?:href|src)="([^"]+)"', html.split('<script>')[0]):
                url = urlsplit(ref)
                if url.scheme or url.netloc or not url.path:
                    continue
                target = (pages / path).parent / url.path
                assert (target / 'index.html' if target.is_dir() else target).is_file(), ref

    home = documents['index.html']
    guide = documents['guides/index.html']
    assert 'class="archive"' not in home and 'id="setupStep"' not in home
    nav = home.split('<nav>', 1)[1].split('</nav>', 1)[0]
    footer = home.split('<footer>', 1)[1].split('</footer>', 1)[0]
    assert 'class="nav-link" href="guides/index.html"' in nav
    assert 'id="resources" href="resources/"' in footer
    for locale in ('', 'zh'):
        assert (SITE / locale / 'resources/index.html').is_file()
        manual = (SITE / locale / 'guides/index.html').read_text(encoding='utf-8')
        for step in ('setup', 'style', 'story', 'review', 'cover', 'resources'):
            assert manual.count(f'id="{step}Step"') == 1, (locale, step)
            assert manual.split('<aside>', 1)[1].split('</aside>', 1)[0].count(f'data-part="{step}"') == 1, (locale, step)
    assert 'id="setupStep"' in guide and guide.count('data-part="') >= 5
    for key in ('quickstart', 'comparison', 'styles', 'faq', 'b9', 'a10', 'b10'):
        anchor = f'<section id="{key}"'
        assert anchor in guide and anchor not in home, key
    for page in (home, guide):
        assert page.count('id="installText"') == page.count('id="getInstall"') == 1
        assert 'npx skills add doorlessai/stickman-video-director --skill directing-stickman-videos' in page

    films = json.JSONDecoder().raw_decode(home.split('const films=', 1)[1])[0]
    sources = json.JSONDecoder().raw_decode(home.split('const sources=', 1)[1])[0]
    ids = {film['key'] for film in films}
    assert {f'{mode}{i}' for mode, count in [('A', 10), ('B', 15)] for i in range(1, count + 1)} == ids
    assert len(ids) == len(films) and set(sources) <= ids
    assert 'src="gallery/showreel.mp4"' in home
    for film in films:
        path = Path(film['src'])
        assert not path.is_absolute() and '..' not in path.parts
        assert (SITE / 'gallery' / (film['key'] + '.jpg')).is_file()
        assert film['duration'] > 0
        if path.parent == Path('media'):
            original = ROOT / 'assets/readme' / path.name
            assert original.is_file(), original
            if pages:
                assert original.read_bytes() == (pages / path).read_bytes(), path
        if pages:
            assert (pages / path).stat().st_size > 0, path

    for file in SITE.rglob('*'):
        assert not file.is_symlink(), file
        if pages and file.is_file():
            assert file.read_bytes() == (pages / file.relative_to(SITE)).read_bytes(), file
    if pages:
        assert (pages / 'gallery/showreel.mp4').stat().st_size > 0
        for i in range(1, 21):
            assert (pages / f'thumbnails/T{i:02}.jpg').is_file()
    print(f'Website OK: {len(films)} films, {len(sources)} inspirations, 3 pages')


if __name__ == '__main__':
    check(Path(sys.argv[1]) if len(sys.argv) > 1 else None)
