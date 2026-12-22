"""Build the guide's vector figures and self-contained reading edition."""
import base64
from html import escape
from pathlib import Path
import re
from markdown_it import MarkdownIt

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / 'docs'
FIG = DOCS / 'figures'
MINT, ORANGE, WHITE, BLUE = '#70efca', '#ffb884', '#f4f8ff', '#a9bfdc'


def label(x, y, title, size=17, color=WHITE, weight=500, anchor='middle'):
    return (f'<text x="{x}" y="{y}" font-family="Arial,sans-serif" font-weight="{weight}" '
            f'font-size="{size}" text-anchor="{anchor}" fill="{color}">{escape(str(title))}</text>')


def line(x, y, u, v, color='#55718c', width=2):
    return f'<path d="M{x} {y}L{u} {v}" stroke="{color}" stroke-width="{width}" stroke-linecap="round"/>'


def panel(x, y, width, first, second, color=MINT):
    return (f'<rect x="{x}" y="{y}" width="{width}" height="64" fill="#162d46" rx="10"/>'
            + label(x + width/2, y+26, first, 18, color, 700)
            + label(x + width/2, y+49, second, 15))


def figure(name, title, parts, height=220):
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 760 {height}" role="img">'
           f'<title>{escape(title)}</title><rect width="760" height="{height}" rx="16" fill="#091b31"/>')
    (FIG / f'{name}.svg').write_text(svg + '\n'.join(parts) + '</svg>\n', encoding='utf-8')


def graph(x, y, inserted=False):
    pos = [(x-52,y+36), (x+92,y+36), (x+20,y-35), (x-138,y+36)]
    drawing = [line(*pos[i], *pos[j], MINT if j == 2 else BLUE, 4)
               for i,j in [(0,2),(1,2),(0,3)]]
    if inserted:
        drawing.append(line(*pos[0], *pos[1], ORANGE, 4))
    for i, (u,v) in enumerate(pos):
        drawing += [f'<circle cx="{u}" cy="{v}" r="21" fill="{MINT if i < 2 else WHITE}"/>',
                    label(u, v+6, 'ABCD'[i], 18, '#091b31', 700)]
    return drawing


def figures():
    FIG.mkdir(exist_ok=True)
    figure('split', 'Worldwide graph partitions', [
        line(380,83,380,130), line(129,104,631,104), line(129,104,129,130), line(631,104,631,130),
        panel(221,17,318,'19,026 historical listings','Unique undirected pairs', WHITE),
        panel(16,127,226,'11,416 visible','Frozen reference graph'),
        panel(267,127,226,'3,805 for training','+ 3,805 unlisted pairs', ORANGE),
        panel(518,127,226,'3,805 for testing','+ 3,805 unlisted pairs', ORANGE)], 208)
    toy = [label(191,35,'Candidate A–B hidden',19,MINT,700), *graph(210,108),
           label(193,201,'Three undirected links',16,BLUE), line(380,22,380,198)]
    for i, row in enumerate(['0011','0010','1100','1000']):
        toy += [label(513+i*50,40,'ABCD'[i],18,MINT,700),label(457,79+i*38,'ABCD'[i],18,MINT,700)]
        for j, bit in enumerate(row):
            toy.append(label(513+j*50,79+i*38,bit,20,WHITE if bit=='1' else BLUE,700 if bit=='1' else 400))
    figure('toy', 'Masked graph and adjacency matrix', toy)
    figure('walk','Two-step probability from A through C to B',[
        label(190,34,'Without A–B',19,MINT,700), *graph(210,105), line(380,20,380,200),
        label(570,34,'With A–B',19,ORANGE,700), *graph(590,105,True),
        label(190,200,'P²[A,B]  =  ½ × ½  =  1/4',19),label(570,200,'P²[A,B]  =  ⅓ × ½  =  1/6',19)])
    chart = [label(22,31,'ROC-AUC',18,WHITE,700,'start'),
             label(302,31,'Full test',17,MINT,700), label(527,31,'Matched subset',17,ORANGE,700)]
    for i,(name,full,matched) in enumerate([('SEAL',.9674,.6583),('WalkPool',.9813,.8221),('Logistic',.9016,.7305)]):
        y = 71 + i*60
        chart.append(label(22,y+6,name,17,WHITE,700,'start'))
        for offset,value,color in [(-10,full,MINT),(12,matched,ORANGE)]:
            chart += [line(150,y+offset,652,y+offset,'#254058',8),
                      line(150,y+offset,150+value*502,y+offset,color,8),
                      label(707,y+offset+5,f'{value:.4f}',16,color,700)]
    chart += [label(150+251*i,241,v,15,BLUE) for i,v in enumerate(['0','0.5','1.0'])]
    figure('difficulty','ROC-AUC by test set', chart, 256)
    figure('runtime','Prediction and record lookup are separate requests',[
        line(183,109,250,109), line(415,109,458,109),line(458,52,458,166),
        line(458,52,494,52,MINT),line(458,166,494,166,ORANGE),
        panel(18,77,165,'Three.js','Airport IDs', WHITE),panel(246,77,170,'Gradio API','Python service',WHITE),
        panel(493,20,249,'Predict · PyTorch','Graph + two checkpoints'),
        panel(493,134,249,'Reveal · lookup','Historical records',ORANGE)])


def embed(match):
    attr, url = match.groups()
    if url.startswith(('https:', 'http:', '#')):
        return match.group()
    target = (DOCS / url).resolve(strict=True)
    relative = target.relative_to(ROOT)
    if attr == 'href':
        return f'href="https://github.com/ibrahimmohsin2005/route-atlas/blob/main/{relative}"'
    mime = {'.svg': 'svg+xml', '.png':'png'}[target.suffix]
    encoded = base64.b64encode(target.read_bytes()).decode()
    return f'src="data:image/{mime};base64,{encoded}"'


def build():
    figures()
    md = MarkdownIt('commonmark', {'html':False}).enable('table')
    intro, *parts = re.split(r'^## ', (DOCS / 'LEARNERS_GUIDE.md').read_text(), flags=re.M)
    cover = md.render(intro).replace('<h1>Route Atlas | A learner’s guide</h1>',
        '<small>AVIATION &nbsp; / &nbsp; GRAPH MACHINE LEARNING</small><h1>Route Atlas</h1><h2>A learner’s guide</h2>')
    sections = [f'<section class="sheet cover" id="cover">{cover}<a href="#index">Explore the chapters →</a></section>']
    contents = []
    for n, part in enumerate(parts,1):
        name, body = part.split('\n',1)
        contents.append(f'<a href="#ch{n}"><b>{n:02}</b> {escape(name)}</a>')
        sections.append(f'<section class="sheet" id="ch{n}"><header><a href="#index">ROUTE ATLAS &nbsp; / &nbsp; CONTENTS</a>'
                        f'<span>CHAPTER &nbsp; {n:02}</span></header><article><h2>{escape(name)}</h2>'
                        f'{md.render(body)}</article><footer>ROUTE ATLAS &nbsp; / &nbsp; A LEARNER’S GUIDE'
                        f'<span>{n+2:02}</span></footer></section>')
    mid = (len(contents)+1)//2
    sections.insert(1, '<section class="sheet" id="index"><header>ROUTE ATLAS &nbsp; / &nbsp; READING MAP</header>'
                    '<h2>Contents</h2><p>Select a chapter. Use the link in each chapter header to return here.</p>'
                    f'<nav><div>{"".join(contents[:mid])}</div><div>{"".join(contents[mid:])}</div></nav>'
                    '<footer>CHAPTER NUMBERS &nbsp; / &nbsp; SELECT TO OPEN<span>02</span></footer></section>')
    css = (Path(__file__).with_name('learners.css')).read_text()
    html = ('<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width">'
            f'<title>Route Atlas | A learner’s guide</title><style>{css}</style><body>'
            + '\n'.join(sections) + '</body></html>')
    html = re.sub(r'(href|src)="([^"]+)"', embed, html)
    (ROOT / 'course/Route_Atlas_Learners_Guide.html').write_text(html,encoding='utf-8')
    print(f'{len(parts)} chapters, {len(sections)} sheets')


if __name__ == '__main__':
    build()
