"""Build docs/pitch/index.html from docs/pitch/src.html, inlining the lens images (docs/pitch/img/*.jpg) as data URIs
so the page is one self-contained file (GitHub Pages, a claude.ai artifact, an e-mail attachment).

    python tools/build_pitch.py
"""
import base64
import re
from pathlib import Path

D = Path(__file__).resolve().parents[1] / 'docs' / 'pitch'


def main():
    src = (D / 'src.html').read_text(encoding='utf-8')

    def img(m):
        data = (D / 'img' / (m.group(1) + '.jpg')).read_bytes()
        return 'data:image/jpeg;base64,' + base64.b64encode(data).decode()
    (D / 'index.html').write_text(re.sub(r'\{\{IMG:([a-z_]+)\}\}', img, src), encoding='utf-8')
    print('wrote', D / 'index.html')


if __name__ == '__main__':
    main()
