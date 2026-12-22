"""Generate the Route Atlas presentation from the measured runs and app captures."""
from __future__ import annotations

import json
from pathlib import Path

from PIL import Image
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION, XL_TICK_MARK
from pptx.enum.dml import MSO_LINE_DASH_STYLE
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
from pptx.oxml import parse_xml
from pptx.oxml.ns import nsdecls
from pptx.util import Inches, Pt


ROOT = Path(__file__).resolve().parents[1]
CAPTURES = ROOT / 'docs' / 'screens'
OUTPUT = ROOT / 'course' / 'Route_Atlas_Slides.pptx'
WIDTH, HEIGHT = 40 / 3, 7.5
BLACK, PANEL, RULE = '000000', '10151C', '283341'
WHITE, SOFT, MUTED = 'F5F7FA', 'CED7E1', 'A1ADBD'
MINT, APRICOT = '91F8D3', 'FFB575'
TYPE = 'Arial'
MODELS = ('seal', 'walkpool')
MODEL_NAMES = ('SEAL', 'WalkPool')
MODEL_COLORS = (MINT, APRICOT)
SEAL_PAPER = 'https://proceedings.neurips.cc/paper/2018/file/53f0d7c537d99b3824f0f99d62ea2428-Paper.pdf'
WALKPOOL_PAPER = 'https://openreview.net/forum?id=CCu6RcUMwK0'
SEAL_CODE = 'https://github.com/muhanzhang/SEAL'
WALKPOOL_CODE = 'https://github.com/DaDaCheng/WalkPooling'
KAGGLE = 'https://www.kaggle.com/datasets/arbazmohammad/world-airports-and-airlines-datasets'
NASA_DAY = 'https://science.nasa.gov/earth/earth-observatory/blue-marble-next-generation/base-topography-bathymetry/'
NASA_NIGHT = 'https://science.nasa.gov/earth/earth-observatory/earth-at-night/maps/'
NASA_CLOUDS = 'https://science.nasa.gov/earth/earth-observatory/the-blue-marble-true-color-global-imagery-at-1km-resolution/'
EOX = 'https://eox.at/2025/03/sentinel-2-cloudless-2024'


def read_json(relative):
    return json.loads((ROOT / relative).read_text(encoding='utf-8'))


def rgb(value):
    return RGBColor.from_string(value)


def text(slide, value, x, y, w, h, *, size=20, color=WHITE, bold=False,
         align=PP_ALIGN.LEFT, hyperlink=None):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    frame = box.text_frame
    frame.auto_size = MSO_AUTO_SIZE.NONE
    frame.vertical_anchor = MSO_ANCHOR.TOP
    frame.word_wrap = True
    frame.margin_left = frame.margin_right = frame.margin_top = frame.margin_bottom = 0
    for index, line in enumerate(value.split('\n')):
        paragraph = frame.add_paragraph() if index else frame.paragraphs[0]
        paragraph.alignment = align
        paragraph.space_before = paragraph.space_after = Pt(0)
        paragraph.line_spacing = Pt(size * 1.13)
        run = paragraph.add_run()
        run.text = line
        if hyperlink:
            run.hyperlink.address = hyperlink
        run.font.name = TYPE
        run.font.size = Pt(size)
        run.font.bold = bold
        run.font.color.rgb = rgb(color)
    return box


def shape(slide, kind, x, y, w, h, fill, outline=None):
    item = slide.shapes.add_shape(kind, Inches(x), Inches(y), Inches(w), Inches(h))
    item.fill.solid()
    item.fill.fore_color.rgb = rgb(fill)
    if outline:
        item.line.color.rgb = rgb(outline)
        item.line.width = Pt(1)
    else:
        item.line.fill.background()
    return item


def box(slide, x, y, w, h, fill=PANEL, outline=None):
    return shape(slide, MSO_SHAPE.RECTANGLE, x, y, w, h, fill, outline)


def line(slide, x1, y1, x2, y2, *, color=RULE, width=1, dashed=False):
    edge = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    edge.line.color.rgb = rgb(color)
    edge.line.width = Pt(width)
    if dashed:
        edge.line.dash_style = MSO_LINE_DASH_STYLE.DASH
    return edge


def image(slide, file, x, y, w, *, crop=(0, 0, 0, 0), alt):
    source = CAPTURES / file
    with Image.open(source) as original:
        pw, ph = original.size
    left, top, right, bottom = crop
    h = w * ph * (1 - top - bottom) / (pw * (1 - left - right))
    picture = slide.shapes.add_picture(str(source), Inches(x), Inches(y), Inches(w), Inches(h))
    picture.crop_left, picture.crop_top, picture.crop_right, picture.crop_bottom = crop
    picture._element.nvPicPr.cNvPr.set('descr', alt)
    return h


def new_slide(deck):
    slide = deck.slides.add_slide(deck.slide_layouts[6])
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = rgb(BLACK)
    return slide


def header(slide, section, title, *, title_size=41):
    text(slide, section.upper(), .65, .49, 11.9, .23, size=11, color=MUTED, bold=True)
    text(slide, title, .65, .98, 12.1, 1.34, size=title_size, bold=True)


def footer(slide, page, source=''):
    line(slide, .65, 7.02, 12.67, 7.02)
    if source:
        text(slide, source, .65, 7.15, 11.34, .22, size=10, color=MUTED)
    text(slide, f'{page:02}', 12.12, 7.13, .55, .22, size=11, color=MUTED, align=PP_ALIGN.RIGHT)


def notes(slide, timing, *paragraphs):
    frame = slide.notes_slide.notes_text_frame
    frame.text = '\n\n'.join((timing, *paragraphs))


def pct(value, places=1):
    return f'{value:.{places}%}'


def chart(slide, x, y, w, h, categories, values, *, maximum, major, format_code, alt):
    data = CategoryChartData()
    data.categories = categories
    for name, series_values in zip(MODEL_NAMES, values):
        data.add_series(name, series_values, number_format=format_code)
    frame = slide.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(x), Inches(y), Inches(w), Inches(h), data)
    frame._element.nvGraphicFramePr.cNvPr.set('descr', alt)
    plot_chart = frame.chart
    background = parse_xml(f'<c:spPr {nsdecls("c", "a")}><a:noFill/><a:ln><a:noFill/></a:ln></c:spPr>')
    plot_chart._chartSpace.insert_element_before(background, 'c:externalData')
    plot_chart.has_legend = False
    plot_chart.font.name = TYPE
    plot_chart.font.size = Pt(12)
    plot_chart.font.color.rgb = rgb(SOFT)
    axis = plot_chart.value_axis
    axis.minimum_scale = 0
    axis.maximum_scale = maximum
    axis.major_unit = major
    axis.has_major_gridlines = True
    axis.major_gridlines.format.line.color.rgb = rgb(RULE)
    axis.major_gridlines.format.line.width = Pt(.55)
    axis.tick_labels.number_format = format_code
    for axis in (axis, plot_chart.category_axis):
        axis.major_tick_mark = XL_TICK_MARK.NONE
        axis.minor_tick_mark = XL_TICK_MARK.NONE
        axis.format.line.fill.background()
        axis.tick_labels.font.name = TYPE
        axis.tick_labels.font.size = Pt(11)
        axis.tick_labels.font.color.rgb = rgb(SOFT)
    plot = plot_chart.plots[0]
    plot.gap_width = 80
    plot.has_data_labels = True
    plot.data_labels.show_value = True
    plot.data_labels.position = XL_LABEL_POSITION.OUTSIDE_END
    plot.data_labels.number_format = format_code
    plot.data_labels.font.name = TYPE
    plot.data_labels.font.size = Pt(12)
    plot.data_labels.font.bold = True
    plot.data_labels.font.color.rgb = rgb(WHITE)
    for series, color in zip(plot.series, MODEL_COLORS):
        series.format.fill.solid()
        series.format.fill.fore_color.rgb = rgb(color)
        series.format.line.fill.background()
    return plot_chart


def metric_pair(slide, label, y, a, b):
    line(slide, .65, y - .12, 6.12, y - .12)
    text(slide, label, .65, y, 2.53, .34, size=16, color=SOFT)
    for x, value in zip((3.27, 4.7), (a, b)):
        text(slide, value, x, y - .025, 1.42, .36, size=19, bold=True)


def fact(slide, x, y, w, head, body, *, accent=WHITE):
    text(slide, head, x, y, w, .4, size=20, color=accent, bold=True)
    text(slide, body, x, y + .49, w, .86, size=16, color=SOFT)


def cover(deck):
    slide = new_slide(deck)
    image(slide, 'route-cover.png', 5.71, .19, 7.57, crop=(.19, 0, .19, .098),
          alt='Route Atlas predicts a historical Chicago to London route with two arcs on a 3D globe.')
    text(slide, 'GRAPH LINK PREDICTION', .66, .92, 4.9, .3, size=12, color=MINT, bold=True)
    text(slide, 'Route\nAtlas', .59, 1.47, 5.1, 2.72, size=82, bold=True)
    text(slide, 'Two models predict a\nhistorical nonstop listing.', .69, 4.46, 4.9, 1.08, size=24, color=SOFT)
    line(slide, .69, 5.83, 4.66, 5.83)
    text(slide, 'Ibrahim Mohsin  ·  24108162\nTalha Zubair  ·  24108188', .69, 6.04, 4.95, .69, size=16)
    text(slide, 'Globe imagery · NASA Earth Observatory and NASA GSFC', 6.0, 7.19, 6.62, .21,
         size=10, color=MUTED, align=PP_ALIGN.RIGHT)
    notes(slide, '0:00–0:35 · 35 seconds',
          'Ask the audience to imagine that one route is missing from a network of airports and historical nonstop listings. Can two graph models recover it from the routes they are allowed to see?',
          'Route Atlas compares SEAL and WalkPool and reveals the historical record after both predictions appear. The screenshot shows a captured test comparison. Choose the route for the live segment during rehearsal.')


def question(deck):
    slide = new_slide(deck)
    header(slide, 'Question', 'Can other routes predict a hidden link?')
    text(slide, 'Did the snapshot list a nonstop\nconnection between these airports?', .66, 2.14, 6.37, 1.38, size=28, bold=True)
    text(slide, 'An airport is a node. A zero-stop listing in either direction becomes one undirected edge.',
         .67, 3.82, 5.75, 1.22, size=20, color=SOFT)
    text(slide, 'The answer describes the historical snapshot. Current service requires a current timetable.',
         .67, 5.27, 5.82, 1.05, size=18, color=MUTED)
    box(slide, 6.79, 2.19, 5.87, 4.16, PANEL, RULE)
    a, b, c = (7.76, 4.98), (11.68, 4.98), (9.72, 3.06)
    for u, v in ((a, c), (b, c)):
        line(slide, *u, *v, color='7E93A8', width=2.3)
    line(slide, *a, *b, color=MINT, width=2.1, dashed=True)
    for label, (x, y) in zip(('A', 'B', 'C'), (a, b, c)):
        shape(slide, MSO_SHAPE.OVAL, x - .23, y - .23, .46, .46, BLACK, WHITE)
        text(slide, label, x - .19, y - .116, .38, .26, size=13, bold=True, align=PP_ALIGN.CENTER)
    text(slide, 'Visible routes', 8.83, 2.52, 1.77, .27, size=14, color=SOFT, align=PP_ALIGN.CENTER)
    text(slide, 'Candidate connection', 8.35, 5.45, 2.74, .34, size=16, color=MINT, bold=True, align=PP_ALIGN.CENTER)
    footer(slide, 2, 'Historical routes · OpenFlights via Kaggle')
    notes(slide, '0:35–1:15 · 40 seconds',
          'Point to A and B. Both connect to C in the visible graph. Shared neighbors are one structural clue, and the models can also use the rest of the local pattern. The candidate A–B edge is withheld before feature extraction.',
          'We normalize reversed and duplicate listings into one undirected zero-stop route. An unlisted pair is absent from this snapshot. It could have had service at another time or been omitted by the dataset.')


def methods(deck, world):
    slide = new_slide(deck)
    header(slide, 'Research papers', 'Same neighborhood, different evidence')
    text(slide, f'Both compact CPU models see a masked, one-hop subgraph of up to {world["settings"]["max_nodes"]} airports.',
         .66, 1.83, 12.0, .55, size=19, color=SOFT)
    details = (
        ('SEAL', 'Zhang and Chen · NeurIPS 2018', 'Label nodes by distance to the two endpoints',
         'Graph convolutions → SortPooling → classifier', 'Uses structural labels and degree features', MINT),
        ('WalkPool', 'Pan, Shi and Dokmanić · ICLR 2022', 'Weight edges and compare two graph variants',
         'Candidate included / omitted → walk features → classifier', 'Uses one attention head and walks of length 2–4', APRICOT),
    )
    for x, (name, authors, insight, flow, adaptation, color) in zip((.66, 6.80), details):
        box(slide, x, 2.60, 5.87, 3.79, PANEL, RULE)
        box(slide, x, 2.60, 5.87, .045, color)
        text(slide, name, x + .26, 2.85, 5.16, .52, size=31, color=color, bold=True)
        text(slide, authors, x + .27, 3.48, 5.18, .31, size=14, color=MUTED)
        text(slide, insight, x + .27, 4.02, 5.24, .76, size=21, bold=True)
        text(slide, flow, x + .27, 4.92, 5.16, .65, size=17, color=SOFT)
        text(slide, adaptation, x + .27, 5.83, 5.18, .35, size=14, color=MUTED)
    footer(slide, 3, 'Papers and author implementations linked on slide 12')
    notes(slide, '1:15–2:20 · 65 seconds',
          'SEAL stands for Subgraphs, Embeddings and Attributes for Link prediction. Our adaptation uses double-radius node labeling, graph convolutions and DGCNN SortPooling. Structural labels express each node’s position relative to A and B. We use local degree features and omit latent node2vec features.',
          'WalkPool learns transition weights, then constructs both the edge-included and edge-omitted graph for every pair. It compares return and cross-endpoint walk probabilities and trace differences for lengths two through four. The candidate receives the same two treatments regardless of its historical label.',
          'Both models use the same bounded input. SEAL expresses local position directly. WalkPool explicitly tests how adding the link would change movement through the graph. The neighborhood cap can hide useful context around hubs, and sparse neighborhoods restrict both methods.')


def split(deck, world):
    slide = new_slide(deck)
    header(slide, 'Worldwide experiment', 'The test edges stay outside the graph')
    text(slide, 'Split unique historical listings into three disjoint sets.', .66, 1.83, 12.0, .5, size=20, color=SOFT)
    lengths = (7.05, 2.35, 2.35)
    partitions = (('60%', 'Visible reference', '223D4D'), ('20%', 'Model fitting', '30404B'), ('20%', 'Final test', '38495A'))
    x = .66
    for w, (amount, label, background) in zip(lengths, partitions):
        box(slide, x, 2.54, w, 1.41, background)
        text(slide, amount, x + .14, 2.67, w - .28, .64, size=38, bold=True, align=PP_ALIGN.CENTER)
        text(slide, label, x + .14, 3.42, w - .28, .3, size=16, color=SOFT, align=PP_ALIGN.CENTER)
        x += w + .13
    for x, number, caption in ((.66, world['reference_edges'], 'visible links'), (4.73, world['test_count'], 'held-out pairs'),
                               (8.80, world['test_positives'], 'listed test pairs')):
        text(slide, f'{number:,}', x, 4.42, 3.74, .83, size=49, bold=True)
        text(slide, caption, x + .025, 5.28, 3.71, .4, size=18, color=SOFT)
    text(slide, 'Both models saw the same frozen graph, pair IDs, and balanced negative samples.', .68, 6.22, 11.81, .35, size=18, color=MUTED)
    footer(slide, 4, f'Worldwide run {world["run_id"]} · Seed {world["settings"]["seed"]}')
    notes(slide, '2:20–3:15 · 55 seconds',
          'The percentages refer to unique historical positive links. The visible reference is fixed at 11,416 edges and includes all 3,283 eligible airports as nodes. Remaining positive links go to fitting and final testing. We sample distinct unlisted pairs from the same airport universe and balance the two classes within fitting and testing.',
          'A stratified part of fitting serves as validation. Both models receive the same ordered test rows and masked graph. Both models use the same 0.50 decision threshold. AUC measures ranking across thresholds, while F1, recall and accuracy depend on that threshold.',
          'The final test contains 3,805 listed and 3,805 unlisted pairs. Because unlisted pairs are sampled and class balance is artificial, the scores cannot be used as real-world flight probabilities.')


def worldwide(deck, world):
    slide = new_slide(deck)
    header(slide, 'Worldwide results', 'WalkPool ranks links better')
    seal, walk = (world[key] for key in MODELS)
    for x, name, color in zip((3.27, 4.7), MODEL_NAMES, MODEL_COLORS):
        text(slide, name, x, 2.14, 1.42, .38, size=19, color=color, bold=True)
    rows = (
        ('ROC-AUC', pct(seal['roc_auc'], 2), pct(walk['roc_auc'], 2)),
        ('Average precision', pct(seal['average_precision'], 2), pct(walk['average_precision'], 2)),
        ('F1', f'{seal["f1"]:.3f}', f'{walk["f1"]:.3f}'),
        ('Accuracy', pct(seal['accuracy'], 2), pct(walk['accuracy'], 2)),
        ('Checkpoint', f'{seal["size_bytes"] / 1024:.1f} KiB', f'{walk["size_bytes"] / 1024:.1f} KiB'),
    )
    for y, (label, *values) in zip((2.74, 3.33, 3.92, 4.51, 5.10), rows):
        metric_pair(slide, label, y, *values)
    auc_margin = (walk['roc_auc'] - seal['roc_auc']) * 100
    text(slide, f'{auc_margin:.2f} percentage points higher ROC-AUC', .66, 5.91, 5.77, .73,
         size=20, color=APRICOT, bold=True)
    box(slide, 6.48, 1.97, 6.19, 4.74, PANEL, RULE)
    text(slide, 'SEAL runs faster', 6.78, 2.26, 5.68, .45, size=26, bold=True)
    text(slide, 'CPU forward pass · milliseconds', 6.8, 2.83, 5.64, .31, size=15, color=MUTED)
    chart(slide, 6.78, 3.24, 5.57, 2.92, ('Median', '95th percentile'),
          ((seal['median_ms'], seal['p95_ms']), (walk['median_ms'], walk['p95_ms'])),
          maximum=.18, major=.04, format_code='0.000', alt='SEAL is faster than WalkPool at both median and 95th percentile CPU inference latency.')
    samples, warmups = (world['latency'][key] for key in ('sample_count', 'warmups'))
    text(slide, f'{samples} timed pairs after {warmups} warmups · one CPU thread', 6.8, 6.22, 5.54, .25, size=13, color=MUTED)
    footer(slide, 5, f'{world["test_count"]:,} test pairs · Checkpoint and latency figures are for our compact adaptations')
    whole = world['latency']['whole_prediction']
    notes(slide, '3:15–4:15 · 60 seconds',
          'WalkPool has the higher ranking metric, average precision, F1 and accuracy on these held-out pairs. The always-listed baseline gives 0.500 ROC-AUC and 50% accuracy on the balanced test. WalkPool also uses the smaller checkpoint. SEAL has the lower latency for the model forward pass and sigmoid.',
          f'Timing uses {samples} identical sampled pairs after {warmups} warmups on one CPU thread. The whole server-side prediction, including shared feature construction and both models, took {whole["median_ms"]:.3f} ms at the median and {whole["p95_ms"]:.3f} ms at p95. These figures exclude API transport and browser rendering.')


def usair_benchmark(deck, usair):
    slide = new_slide(deck)
    header(slide, 'Published benchmark', 'USAir shows the same ordering')
    text(slide, f'ROC-AUC · mean ± standard deviation across {usair["split_count"]} shared 90/10 splits',
         .66, 1.85, 12.0, .45, size=18, color=SOFT)
    published = ((97.09, .70), (98.68, .48))
    head = (('Model', .87, 2.00), ('Paper result', 3.68, 3.17), ('Route Atlas', 7.10, 3.16), ('Difference', 10.38, 2.09))
    box(slide, .65, 2.59, 12.02, 2.60, PANEL, RULE)
    for label, x, w in head:
        text(slide, label, x, 2.83, w, .37, size=15, color=MUTED, bold=True)
    for index, (name, color, key, (paper_mean, paper_sd)) in enumerate(zip(MODEL_NAMES, MODEL_COLORS, MODELS, published)):
        y = 3.36 + index * .82
        current_mean = usair[key]['roc_auc_mean'] * 100
        current_sd = usair[key]['roc_auc_std'] * 100
        line(slide, .87, y, 12.45, y)
        for (_, x, w), value in zip(head, (name, f'{paper_mean:.2f} ± {paper_sd:.2f}%',
                                            f'{current_mean:.2f} ± {current_sd:.2f}%',
                                            f'{current_mean - paper_mean:+.2f} pp'.replace('-', '−'))):
            text(slide, value, x, y + .17, w, .52, size=25, color=color if value == name else WHITE, bold=True)
    text(slide, 'Paper variants used different inputs', .66, 5.55, 11.95, .41, size=21, bold=True)
    text(slide, 'SEAL’s latent-feature result used node2vec. WalkPool’s published result used distance labels.',
         .66, 6.04, 11.93, .69, size=18, color=SOFT)
    footer(slide, 6, 'Sources · Zhang and Chen, Tables 1–2 · Pan, Shi and Dokmanić, Table 2 · artifacts/usair-summary.json')
    notes(slide, '4:15–5:05 · 50 seconds',
          'Use USAir for the paper comparison. Both compact implementations run on the same ten published 90/10 splits, score the same rows, and preserve the WalkPooling release’s shared split convention. The numbers here are mean and standard deviation, not confidence intervals.',
          'SEAL’s published 97.09% is the node2vec variant in Table 2. The structure-only Table 1 result is 96.62 ± 0.72%. Our compact degree-and-structure model is 97.04%. WalkPool’s published 98.68% is for the distance-label variant. Ours uses compact degree inputs and one attention head and reaches 98.13%. These gaps reflect the combined effects of model features, subgraph choices and training.',
          f'SEAL published tables · {SEAL_PAPER}#page=8\nWalkPool paper · {WALKPOOL_PAPER}\nAuthors’ USAir splits · {WALKPOOL_CODE}/tree/main/data')


def sparse(deck, world):
    slide = new_slide(deck)
    header(slide, 'Limits of structural prediction', 'Isolated airports are harder to recover')
    cohort = world['cohorts']['isolated_airport']
    nearby = world['cohorts']['within_1500_km_nonisolated']
    box(slide, .65, 1.95, 7.55, 4.81, PANEL, RULE)
    text(slide, 'Recall on historically listed pairs', .91, 2.20, 6.88, .43, size=22, bold=True)
    for x, name, color in zip((.92, 2.04), MODEL_NAMES, MODEL_COLORS):
        text(slide, name, x, 2.76, 1.32, .29, size=14, color=color, bold=True)
    chart(slide, .88, 3.08, 7.0, 3.40, ('All test positives', 'At least one isolated airport'),
          tuple((world[key]['recall'], cohort[key]['recall']) for key in MODELS),
          maximum=1, major=.25, format_code='0.0%', alt='Overall recall is 87.8% for SEAL and 89.7% for WalkPool. Recall on isolated airport pairs drops to 6.2% and 37.1%.')
    text(slide, f'{cohort["pairs"]:,}', 8.57, 2.09, 3.88, .88, size=52, bold=True)
    text(slide, 'test pairs with an airport that has no visible routes', 8.60, 3.00, 3.96, .85, size=19, color=SOFT)
    line(slide, 8.60, 4.05, 12.64, 4.05)
    text(slide, f'{cohort["positives"]:,} were historically listed', 8.60, 4.31, 3.9, .43, size=18, bold=True)
    text(slide, 'Nearby, non-isolated pairs also had lower ROC-AUC than the full test.',
         8.60, 4.96, 3.94, .93, size=17, color=SOFT)
    text(slide, f'{pct(nearby["seal"]["roc_auc"], 2)} SEAL   ·   {pct(nearby["walkpool"]["roc_auc"], 2)} WalkPool',
         8.6, 6.00, 3.99, .57, size=15, color=MUTED)
    footer(slide, 7, 'Recall uses the 0.50 threshold · Nearby means within 1,500 km with two non-isolated endpoints')
    notes(slide, '5:05–5:55 · 50 seconds',
          'An isolated airport has zero degree in the sampled visible reference graph. A route can be listed in the snapshot and still yield almost no structural evidence in the reference network.',
          f'In {cohort["pairs"]:,} pairs with an isolated airport, {cohort["positives"]} are listed. SEAL recovers {cohort["seal"]["confusion"][1][1]} and WalkPool recovers {cohort["walkpool"]["confusion"][1][1]} of those positives. Both are substantially below their overall recall.',
          f'The nearby non-isolated cohort contains {nearby["pairs"]:,} pairs and {nearby["positives"]:,} positives. Its lower AUC is a warning about the ease of some random negatives. The cohorts overlap with the full test, and class mixtures differ.')


def disagreements(deck, world, predictions):
    matches = {key: 0 for key in MODELS}
    threshold = world['threshold']
    for prediction in predictions:
        decisions = {key: prediction[key] >= threshold for key in MODELS}
        if decisions['seal'] == decisions['walkpool']:
            continue
        for key in MODELS:
            matches[key] += decisions[key] == bool(prediction['label'])
    count = sum(matches.values())
    slide = new_slide(deck)
    header(slide, 'Case-level evaluation', 'Where the verdicts disagree')
    image(slide, 'route-disagreement.png', 4.66, 1.79, 8.0,
          alt='A captured disagreement compares an Islamabad to Bandar Seri Begawan pair on the globe.')
    text(slide, f'{count:,}', .65, 2.12, 3.74, 1.11, size=69, bold=True)
    text(slide, f'{pct(count / len(predictions), 1)} of held-out pairs', .67, 3.29, 3.78, .42, size=20, color=SOFT)
    left = .67
    for key, color in zip(MODELS, MODEL_COLORS):
        segment = 3.65 * matches[key] / count
        box(slide, left, 4.01, segment, .13, color)
        left += segment
    for key, name, color, y in zip(MODELS, MODEL_NAMES, MODEL_COLORS, (4.40, 4.98)):
        text(slide, f'{matches[key]:,}', .66, y - .085, .93, .55, size=30, color=color, bold=True)
        text(slide, f'{name} correct', 1.72, y, 2.46, .4, size=18)
    text(slide, 'A disagreement can be opened from Benchmarks.', .67, 5.80, 3.75, .82, size=17, color=MUTED)
    footer(slide, 8, 'Recorded correctness from the test snapshot · Captured comparison · NASA globe imagery')
    notes(slide, '5:55–6:45 · 50 seconds',
          f'Apply the fixed 0.50 threshold to both model scores. They give opposite verdicts on {count} test rows. With opposite binary verdicts and one observed label, exactly one model is right on each of these rows. WalkPool is right {matches["walkpool"]} times and SEAL {matches["seal"]} times.',
          'The benchmark sample tells the audience how the models trade off across the test. The screenshot shows a single captured disagreement before revealing the record. In the app, open a benchmark disagreement and read both verdicts before revealing. Choose the demo case yourself.')


def demo(deck):
    slide = new_slide(deck)
    header(slide, 'Live demo', 'Predict, discover and explain')
    image(slide, 'route-discovery.png', 4.55, 1.78, 8.11,
          alt='The desktop globe displays ranked destinations from Karachi with archival record results.')
    steps = (
        ('Predict a pair', 'Compare both scores, then reveal the record.'),
        ('Discover from Karachi', 'Rank destinations. Reveal the top-ten matches.'),
        ('Explain a score', 'Open a destination and inspect edge sensitivity.'),
    )
    for (head, body), y in zip(steps, (2.15, 3.58, 5.01)):
        fact(slide, .67, y, 3.62, head, body)
    footer(slide, 9, 'Captured Discover view · NASA globe imagery')
    notes(slide, '6:45–8:30 · 105 seconds',
          'Spend about 30 seconds on Predict. Choose a prepared pair, read the scores, identify whether the pair is held out or exploratory, and reveal the archive entry.',
          'Spend about 45 seconds on Discover. Select Karachi, choose WalkPool and set the cutoff to ten. Read the first few scores and reveal records. Five of ten suggestions match the snapshot. They recover five of the twelve hidden listings.',
          'Spend about 30 seconds opening a suggestion and choosing Explain. Point to a visible edge and read both score changes after removing it. If the local service stalls, use captured comparisons on slides 8 and 9 and the explanation on slide 13.')


def integration(deck):
    slide = new_slide(deck)
    header(slide, 'Three.js and Gradio', 'Six calls connect the local workflow')
    groups = (
        ('Pair comparison', (('/pairs', 'Catalog, held-out pairs and metrics'),
                             ('/compare', 'Scores the pair with both checkpoints'),
                             ('/reveal', 'Looks up the listing and carrier names'))),
        ('Discovery and explanation', (('/discover', 'Returns up to 20 destinations per model'),
                                       ('/recover', 'Checks ranked candidates against the archive'),
                                       ('/explain', 'Returns the subgraph and edge-removal deltas'))),
    )
    for x, (label, calls) in zip((.65, 6.8), groups):
        text(slide, label, x, 2.08, 5.65, .42, size=23, bold=True)
        for i, (endpoint, detail) in enumerate(calls):
            y = 2.76 + i * .95
            text(slide, endpoint, x, y, 5.65, .31, size=19, color=MINT, bold=True)
            text(slide, detail, x, y + .35, 5.65, .35, size=16, color=SOFT)
    line(slide, .65, 5.68, 12.66, 5.68)
    text(slide, 'Gradio JavaScript client verified locally', .65, 5.96, 5.92, .48, size=19, bold=True)
    text(slide, 'Model repositories, Space and site await publication.', 6.8, 5.96, 5.86, .63, size=16, color=SOFT)
    footer(slide, 10, 'React Three Fiber / Three.js · Gradio Space staged locally')
    notes(slide, '8:30–9:25 · 55 seconds',
          'The Gradio JavaScript client calls the staged service. The same service backs the local FastAPI endpoints. Pair comparison and discovery use the original CPU checkpoints, and each has a separate archive lookup.',
          'Explain rebuilds and rescores perturbed inputs using the same checkpoints. The run ID and selected IDs associate results with the current workflow.',
          'The model repositories, hosted Space and website await publication and public URL verification.')


def conclusion(deck, world):
    slide = new_slide(deck)
    header(slide, 'Conclusion', 'Better rankings, harder sparse routes')
    rows = (
        (1, 'WalkPool ranked held-out routes better',
         f'{pct(world["walkpool"]["roc_auc"], 2)} ROC-AUC worldwide. The two methods ranked in the same order on USAir.', APRICOT),
        (2, 'SEAL was faster at inference',
         f'SEAL’s median CPU forward pass took {world["seal"]["median_ms"]:.3f} ms. WalkPool had the smaller checkpoint.', MINT),
        (3, 'Sparse routes exposed both models’ limits',
         'Recall fell when an endpoint had zero degree in the reference graph.', SOFT),
    )
    for (num, head, body, color), y in zip(rows, (2.28, 3.75, 5.22)):
        line(slide, .67, y - .25, 12.65, y - .25)
        text(slide, f'{num:02}', .67, y + .026, .53, .43, size=16, color=color, bold=True)
        text(slide, head, 1.32, y, 11.21, .54, size=27, bold=True)
        text(slide, body, 1.33, y + .64, 11.15, .41, size=17, color=SOFT)
    footer(slide, 11, 'Route Atlas · Ibrahim Mohsin and Talha Zubair')
    notes(slide, '9:25–10:00 · 35 seconds',
          'WalkPool ranks the pairs better and keeps a smaller checkpoint, while SEAL’s forward pass is faster. Recall drops sharply for isolated airports even though aggregate AUC is high.',
          'Both models use network structure to predict historical listings, and the audience can check those predictions against the separate record. These results apply to the historical sample and these compact model variants.')


def references(deck):
    slide = new_slide(deck)
    header(slide, 'References', 'Papers, data and imagery')
    for heading, x, y in (('Research', .66, 2.01), ('Imagery and software', 7.02, 2.01)):
        text(slide, heading, x, y, 5.52, .42, size=22, bold=True)
    sources = (
        (.66, 2.66, 'Zhang and Chen · NeurIPS 2018', SEAL_PAPER, 'Link Prediction Based on Graph Neural Networks', SEAL_CODE, 'Author code'),
        (.66, 3.70, 'Pan, Shi and Dokmanić · ICLR 2022', WALKPOOL_PAPER, 'Neural Link Prediction with Walk Pooling', WALKPOOL_CODE, 'Author code and USAir splits'),
        (.66, 4.77, 'OpenFlights · Kaggle snapshot', KAGGLE, 'Historical airport and route data', 'https://openflights.org/data.php', 'OpenFlights field definitions'),
        (.66, 5.76, 'OurAirports', 'https://ourairports.com/data/', 'Airport and runway metadata', None, None),
        (7.02, 2.66, 'NASA Earth Observatory and NASA GSFC', NASA_DAY, 'Blue Marble day imagery, Black Marble nights, cloud composite', NASA_NIGHT, 'NASA Earth at Night'),
        (7.02, 3.87, 'EOX IT Services GmbH · EOxCloudless', EOX, 'Modified Copernicus Sentinel data 2024 · CC BY-NC-SA 4.0', 'https://cloudless.eox.at/', 'EOxCloudless imagery'),
        (7.02, 5.07, 'Three.js, React Three Fiber and Gradio', 'https://threejs.org/', 'Rendering and API integration. PyTorch for model fitting and inference.', 'https://www.gradio.app/', 'Gradio'),
    )
    for x, y, label, url, description, extra, extra_label in sources:
        text(slide, label, x, y, 5.59, .34, size=17, color=MINT, bold=True, hyperlink=url)
        text(slide, description, x, y + .36, 5.59, .49, size=13, color=SOFT)
        if extra:
            text(slide, extra_label, x, y + .75, 5.61, .24, size=11, color=MUTED, hyperlink=extra)
    footer(slide, 12, 'Measured results · artifacts/world/metrics.json, artifacts/world/predictions.json and artifacts/usair-summary.json')
    notes(slide, 'Appendix · leave off the running clock',
          f'Zhang and Chen, NeurIPS 2018. {SEAL_PAPER}\nAuthor implementation · {SEAL_CODE}',
          f'Pan, Shi and Dokmanić, ICLR 2022. {WALKPOOL_PAPER}\nPreprint · https://arxiv.org/abs/2110.04375\nAuthor implementation and shared USAir splits · {WALKPOOL_CODE}',
          f'Worldwide historical data · {KAGGLE}\nOpenFlights definitions · https://openflights.org/data.php\nOurAirports metadata · https://ourairports.com/data/',
          f'NASA Earth Observatory and NASA GSFC Blue Marble day textures · {NASA_DAY}\nBlack Marble 2016 night imagery · {NASA_NIGHT}\nCloud composite · {NASA_CLOUDS}\nEOxCloudless by EOX IT Services GmbH, contains modified Copernicus Sentinel data 2024 · {EOX}\nCC BY-NC-SA 4.0 · https://creativecommons.org/licenses/by-nc-sa/4.0/',
          'Core software · https://threejs.org/ · https://r3f.docs.pmnd.rs/ · https://react.dev/ · https://vite.dev/ · https://lucide.dev/ · https://www.gradio.app/ · https://pytorch.org/ · https://numpy.org/ · https://scikit-learn.org/ · https://python-pptx.readthedocs.io/',
          'Local run files provide the exact measured results. The Python implementation names and setup are in docs/models.md. Package versions are pinned in requirements.txt and web/package-lock.json.')


def discovery_appendix(deck):
    study = read_json('artifacts/evaluation.json')
    ranking = study['ranking']
    assert study['source_run_id'] == read_json('artifacts/world/metrics.json')['run_id']
    slide = new_slide(deck)
    header(slide, 'Appendix   /   Route Atlas experiments', 'Recovering hidden routes from Karachi', title_size=36)
    image(slide, 'route-discovery.png', .65, 1.91, 7.8,
          alt='The discovery view shows the destination shortlist for Karachi.')
    fact(slide, 8.77, 2.01, 3.85, '5 hits in the top 10',
         'WalkPool ranked 3,256 candidates. The archive held 12 hidden links.', accent=APRICOT)
    fact(slide, 8.77, 3.62, 3.85, f"Across {ranking['origin_count']} origins",
         f"Mean precision at 10 was {pct(ranking['models']['seal']['precision_at_10'])} for SEAL and {pct(ranking['models']['walkpool']['precision_at_10'])} for WalkPool.", accent=MINT)
    fact(slide, 8.77, 5.15, 3.85, 'Explain a prediction',
         'Hide one nearby link. Run the same model again and measure the change.')
    footer(slide, 13, 'Supplementary evaluation · artifacts/evaluation.json · OpenFlights historical records · NASA imagery')
    notes(slide, 'Appendix · optional questions',
          'Choose Discover and select Karachi. Reveal the records after explaining the two rankings. The original checkpoints are unchanged. The service scores all other airports after excluding reference neighbors and the fitting pool, including validation. It sorts by descending score and ascending destination ID for ties. A cross marks absence from the archive.',
          'This is a strong example. The 48-origin average samples airports that have at least one hidden listing. Explain rebuilds the input after removing each visible edge. A positive delta means the original score was higher. WalkPool itself compares walks with and without the candidate edge.',
          'The matched test contains 108 listed and 108 unlisted pairs. Original ROC-AUC falls to 0.6583 for SEAL and 0.8221 for WalkPool. Attribute experiments use separate copies of each architecture.')


def study_appendix(deck):
    slide = new_slide(deck)
    header(slide, 'Appendix   /   Worldwide study', 'Results under harder conditions')
    findings = (
        ('Matched pairs', 'ROC-AUC fell to 0.6583 for SEAL and 0.8221 for WalkPool on 216 rows matched by distance and endpoint degree.'),
        ('U.S. label holdout', 'On 2,067 U.S.-incident rows, ROC-AUC was 0.9759 and 0.9860 after removing U.S. fitting labels. The reference graph retained U.S. edges.'),
        ('Calibration', 'Balanced-test Brier scores were 0.0663 and 0.0526. The scores concern archive labels in a balanced sample.'),
        ('Separate input variants', 'With coordinates and elevation, full-test ROC-AUC reached 0.9838 and 0.9918 in separately retrained models.'),
    )
    for i, (label, detail) in enumerate(findings):
        fact(slide, .65 + (i % 2) * 6.16, 2.22 + (i // 2) * 2.05, 5.7, label, detail,
             accent=MINT if i % 2 == 0 else APRICOT)
    footer(slide, 14, 'Supplementary evaluation · artifacts/evaluation.json')
    notes(slide, 'Appendix · optional questions',
          'All 216 matched test pairs share a reference neighbor. The five-heuristic logistic ensemble scored 0.7305 ROC-AUC on that subset.',
          'The original checkpoints scored 0.9710 and 0.9864 on the same U.S.-incident subset. U.S. label removal left 5,614 fitting and validation rows. This is a transductive test with 2,374 U.S.-incident edges in the reference graph.',
          'Three seeds on the fixed split gave mean ROC-AUC of 0.9722 and 0.9814. Bootstrap intervals condition on the source checkpoints and class balance. Shared airports can understate uncertainty.',
          'WalkPool feature ablations scored 0.9804 without node features, 0.9797 without link features and 0.9817 without graph features. The live demo uses the two structural checkpoints.')



def validate(deck):
    assert len(deck.slides) == 14
    assert sum(shape.has_chart for slide in deck.slides for shape in slide.shapes) == 2
    for number, slide in enumerate(deck.slides, 1):
        assert len(slide.notes_slide.notes_text_frame.text) > 90, f'Slide {number} lacks notes'
        for shape in slide.shapes:
            assert shape.left >= 0 and shape.top >= 0, (number, shape.name)
            assert shape.left + shape.width <= deck.slide_width, (number, shape.name)
            assert shape.top + shape.height <= deck.slide_height, (number, shape.name)


def main():
    world = read_json('artifacts/world/metrics.json')
    usair = read_json('artifacts/usair-summary.json')
    predictions = read_json('artifacts/world/predictions.json')
    if len(predictions) != world['test_count']:
        raise ValueError('The test predictions and benchmark metrics are from different runs.')
    deck = Presentation()
    deck.slide_width = Inches(WIDTH)
    deck.slide_height = Inches(HEIGHT)
    deck.core_properties.title = 'Route Atlas'
    deck.core_properties.subject = 'Comparing SEAL and WalkPool on historical nonstop airport links'
    deck.core_properties.author = 'Ibrahim Mohsin and Talha Zubair'
    cover(deck)
    question(deck)
    methods(deck, world)
    split(deck, world)
    worldwide(deck, world)
    usair_benchmark(deck, usair)
    sparse(deck, world)
    disagreements(deck, world, predictions)
    demo(deck)
    integration(deck)
    conclusion(deck, world)
    references(deck)
    discovery_appendix(deck)
    study_appendix(deck)
    validate(deck)
    OUTPUT.parent.mkdir(exist_ok=True)
    deck.save(OUTPUT)
    print(f'Wrote {OUTPUT.relative_to(ROOT)} with {len(deck.slides)} slides')


if __name__ == '__main__':
    main()
