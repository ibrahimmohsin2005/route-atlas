"""Render the classroom planning and proposal PDFs from the repository root."""
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Paragraph

ROOT = Path(__file__).resolve().parents[1]
WIDTH, HEIGHT = 595, 842
LEFT, BODY = 45, 505
INK = "#EBF4FA"
MUTED = "#A7BAC9"
MINT = "#91F8D3"
PEACH = "#FFB575"
PANEL = "#142536"
SEAL = "https://proceedings.neurips.cc/paper/2018/file/53f0d7c537d99b3824f0f99d62ea2428-Paper.pdf"
WALKPOOL = "https://openreview.net/pdf/ad031c5e836c55357e2f13cdb18fa502a7eecc80.pdf"
FONT_DIR = Path("/System/Library/Fonts/Supplemental")
AUTHORS = "Ibrahim Mohsin  /  24108162     ·     Talha Zubair  /  24108188"


class Document:
    def __init__(self, filename, name, pages):
        self.canvas = Canvas(str(ROOT / filename), pagesize=(WIDTH, HEIGHT))
        self.canvas.setTitle(f"Route Atlas · {name}")
        self.canvas.setAuthor("Ibrahim Mohsin and Talha Zubair")
        self.name = name.upper()
        self.pages = pages
        self.page = 0

    def box(self, x, y, width, height, fill):
        self.canvas.setFillColor(colors.HexColor(fill))
        self.canvas.rect(x, HEIGHT - y - height, width, height, stroke=0, fill=1)

    def paragraph(self, copy, x, y, width=BODY, size=11, color=INK, bold=False):
        style = ParagraphStyle(
            "atlas", fontName="Atlas Bold" if bold else "Atlas",
            fontSize=size, leading=size * 1.38, textColor=colors.HexColor(color),
        )
        block = Paragraph(copy, style)
        _, height = block.wrap(width, HEIGHT)
        if y + height > 784:
            raise ValueError(f"Page {self.page} body overlaps footer at {y + height:.0f}")
        block.drawOn(self.canvas, x, HEIGHT - y - height)
        return y + height

    def start(self, title, deck):
        self.page += 1
        self.box(0, 0, WIDTH, HEIGHT, "#091522")
        self.box(LEFT, 38, BODY, 1, "#355267")
        self.paragraph(f"ROUTE ATLAS  /  {self.name}", LEFT, 48, size=9, color=MINT, bold=True)
        self.paragraph(title, LEFT, 86, size=31, bold=True)
        self.paragraph(deck, LEFT, 142, size=12, color=MUTED)
        self.box(LEFT, 797, BODY, 1, "#355267")
        self.canvas.setFont("Atlas", 9)
        self.canvas.setFillColor(colors.HexColor(MUTED))
        self.canvas.drawString(LEFT, 27, AUTHORS)
        self.canvas.drawRightString(LEFT + BODY, 27, f"{self.page:02d} / {self.pages:02d}")

    def section(self, title, copy, y):
        self.paragraph(title, LEFT, y, size=14, color=MINT, bold=True)
        return self.paragraph(copy, LEFT, y + 26) + 23

    def image(self, filename, x, y, width, height):
        source = ImageReader(str(ROOT / "docs" / "screens" / filename))
        self.box(x, y, width, height, PANEL)
        self.canvas.drawImage(
            source, x, HEIGHT - y - height, width, height,
            preserveAspectRatio=True, anchor="c",
        )

    def metrics(self, rows, y):
        self.box(LEFT, y, BODY, 26, PANEL)
        for x, label, color in ((LEFT + 10, "ROC AUC", MUTED), (370, "SEAL", MINT),
                                (455, "WALKPOOL", PEACH)):
            self.paragraph(label, x, y + 6, width=91, size=9, color=color, bold=True)
        y += 26
        for label, seal, walkpool in rows:
            self.box(LEFT, y + 25, BODY, 0.7, "#334A5B")
            self.paragraph(label, LEFT + 10, y + 5, width=310, size=10)
            self.paragraph(seal, 370, y + 5, width=75, size=10)
            self.paragraph(walkpool, 455, y + 5, width=95, size=10)
            y += 26
        return y + 20

    def finish(self):
        self.canvas.showPage()

    def save(self):
        self.canvas.save()


def sources(document, y):
    document.paragraph(
        f'<link href="{SEAL}" color="{MINT}">[1] SEAL paper</link> · '
        f'<link href="https://github.com/muhanzhang/SEAL" color="{MINT}">Author code</link>'
        f' &nbsp;&nbsp; <link href="{WALKPOOL}" color="{PEACH}">[2] WalkPool paper</link> · '
        f'<link href="https://github.com/DaDaCheng/WalkPooling" color="{PEACH}">Author code</link>',
        LEFT, y, size=10,
    )


def proposal():
    doc = Document("Route_Atlas_Paper_Proposal.pdf", "Paper proposal", 1)
    doc.start("Predicting missing flight routes",
              "For instructor review · 22 December 2026")
    y = doc.section("Research question",
                    "Given a partial airport network, which model ranks hidden archival nonstop "
                    "listings more accurately?", 181)
    y = doc.section("SEAL [1] · Zhang and Chen, NeurIPS 2018",
                    "<i>Link Prediction Based on Graph Neural Networks</i> extracts a neighborhood "
                    "around two endpoints, labels nodes by their distances from those endpoints "
                    "and classifies the resulting graph.", y)
    y = doc.section("WalkPool [2] · Pan, Shi and Dokmanić, ICLR 2022",
                    "<i>Neural Link Prediction with Walk Pooling</i> compares learned walk "
                    "probabilities in graphs with the candidate link present and absent.", y)
    y = doc.section("Shared USAir benchmark",
                    "WalkPool §4.1 describes reusing SEAL’s training and test pairs. At 90% "
                    "observed links, the papers report mean ROC AUC of 97.09% for SEAL with latent "
                    "features and 98.68% for WalkPool with distance labels. Our bounded adaptations "
                    "have completed ten paired local splits, measuring 97.04% and 98.13%.", y)
    y = doc.section("Worldwide extension and deployment status",
                    "The local Three.js globe displays both scores and reveals the archival record "
                    "separately. It also supports destination ranking and edge-removal sensitivity. "
                    "Supplementary evaluation includes matched pairs, ranking and geographic tests. "
                    "Hugging Face model repositories and Spaces remain pending.", y)
    doc.box(LEFT, y, BODY, 72, PANEL)
    doc.paragraph("DECISION REQUESTED", LEFT + 13, y + 10, size=9, color=PEACH, bold=True)
    doc.paragraph("May we use SEAL and WalkPool for the course paper comparison and submit "
                  "their shared USAir evaluation and worldwide archival extension?",
                  LEFT + 13, y + 30, width=BODY - 26)
    sources(doc, y + 87)
    doc.finish()
    doc.save()


def plan():
    doc = Document("Route_Atlas_Plan.pdf", "Implementation plan", 4)
    doc.start("A globe for missing links",
              "Delivery record · 22 December 2026 · Local research and integration reviewed")
    doc.image("route-predicted.png", LEFT, 182, BODY, 318)
    doc.paragraph("Local Three.js comparison · NASA Earth imagery · Both scores precede the archive reveal",
                  LEFT, 514, size=9, color=MUTED)
    y = doc.section("The comparison",
                    "Pick two airports and compare SEAL’s solid mint arc with WalkPool’s dashed "
                    "apricot arc. The separate reveal checks whether a nonstop connection in "
                    "either direction was listed in the snapshot.", 552)
    y = doc.section("From concept to delivery",
                    "The 20 December review accepted the original globe, paired API and course artifacts. "
                    "On 21 December the globe added airport inspection, distance measurement, unrestricted "
                    "pair selection and offline startup. The 22 December work added discovery, sensitivity "
                    "and the supplementary evaluation.", y)
    doc.paragraph("Instructor approval, submission and Hugging Face deployment remain pending.",
                  LEFT, y + 1, size=11, color=PEACH, bold=True)
    doc.finish()

    doc.start("Choose, rank and explain", "Each workflow uses the locally staged SEAL and WalkPool checkpoints.")
    doc.image("route-discovery.png", LEFT, 185, 246, 176)
    doc.image("route-explain.png", LEFT + 259, 185, 246, 176)
    doc.paragraph("Destination ranking", LEFT, 366, size=9, color=MUTED)
    doc.paragraph("Edge-removal sensitivity", LEFT + 259, 366, size=9, color=MUTED)
    y = doc.section("Predict any pair",
                    "Search or pick any two distinct airports. There are 5,387,403 unordered "
                    "pairs across 3,283 airports. The candidate link is masked at inference. "
                    "Free exploration may include pairs used in training. Benchmark results "
                    "use the fixed 7,610 held-out pairs.", 408)
    y = doc.section("Discover destinations",
                    "Choose one origin, a model and a top 5, 10 or 20 cutoff. Rank all candidates "
                    "after excluding the origin, its reference neighbors and all training-partition pairs. "
                    "A separate reveal grades ranked destinations against the archive.", y)
    y = doc.section("Explain prediction",
                    "Remove each visible input edge in turn and rerun both models. Score changes "
                    "measure local sensitivity. Rebuilding the bounded neighborhood can change "
                    "its nodes and labels, and the individual effects can interact.", y)
    doc.section("Inspect and measure",
                "Open airport details and imagery or measure a great-circle distance in kilometres, "
                "statute miles or nautical miles. The measurement and airport views link to Predict.", y)
    doc.finish()

    doc.start("What the models recovered",
              "SEAL [1] classifies labeled neighborhoods. WalkPool [2] compares learned walks with the "
              "candidate edge present and absent.")
    y = doc.metrics([
        ("Published USAir variants · 90% observed (%)", "97.09 ± 0.70", "98.68 ± 0.48"),
        ("Local USAir adaptations · ten shared splits (%)", "97.04 ± 0.54", "98.13 ± 0.44"),
        ("Worldwide run · 7,610 balanced test pairs", "0.9674", "0.9813"),
        ("Worldwide matched subset · 216 test pairs", "0.6583", "0.8221"),
        ("Matched subset · offline airport attributes", "0.7561", "0.8290"),
    ], 195)
    y = doc.section("Frozen worldwide experiment",
                    "Run 28beba1ffd1eaeea uses 19,026 undirected archival listings. Seed 42 reserves "
                    "60% of positives for the reference graph, 20% for training and 20% for testing. "
                    "Validation comes from the training partition. Both models score identical "
                    "test IDs with a masked target edge.", y)
    y = doc.section("Supplementary evaluation",
                    "Five paper heuristics and a fitted logistic ensemble accompany three fixed-split "
                    "training seeds, row-bootstrap intervals, calibration and WalkPool feature ablations. "
                    "The matched set requires shared reference neighbors and matches on degree and "
                    "distance. Destination ranking is evaluated across 48 origins.", y)
    y = doc.section("Geographic study",
                    "Separate cohorts describe distance and endpoint-country match. The U.S. label "
                    "holdout retains U.S. reference edges and removes U.S.-incident training and "
                    "validation pairs. Offline variants add coordinates and elevation to both models. "
                    "The served checkpoints retain their structural inputs.", y)
    doc.paragraph("See docs/evaluation.md for cohort counts, uncertainty and archive limitations.",
                  LEFT, y, size=10, color=MUTED)
    sources(doc, y + 27)
    doc.finish()

    doc.start("Classroom hand-in", "Local artifacts are available. The instructor’s approval and the public links remain pending.")
    y = doc.section("Course requirements",
                    "Submit a 6–10 page research report, reproducible notebook or repository, "
                    "two model links with cards, a working API Space, Three.js source and a live "
                    "site link, a 2–3 minute demo, and slides for the written brief’s 10-minute "
                    "presentation. Confirm any shorter slot with the instructor.", 187)
    y = doc.section("Delivered locally",
                    "The course folder contains the report, slides, video and presenter notes. "
                    "The notebook and source support the paired experiment. Start the local stack "
                    "with npm run dev or use npm run dev -- --offline to skip external imagery "
                    "requests. Screen recordings and browser review cover desktop and phone emulation.", y)
    y = doc.section("Verification and remaining checks",
                    "Local review exercised live prediction, separate reveal, distance, ranking, "
                    "sensitivity, request errors, reduced motion and simulated WebGL loss. "
                    "Physical-phone performance and assistive-technology checks remain open.", y)
    y = doc.section("Hugging Face deployment",
                    "After authorization and redistribution review, publish the two staged model "
                    "repositories, the Gradio API Space and the Static Space. Test the live globe "
                    "and archive reveal signed out. Keep the private repository and classroom "
                    "bundle private. Follow docs/deployment.md.", y)
    y = doc.section("Learner’s guide",
                    "Use docs/LEARNERS_GUIDE.md or course/Route_Atlas_Learners_Guide.pdf for the "
                    "walkthrough of the interface, experiments and course materials.", y)
    doc.paragraph("Use the paper proposal to request approval of both papers and the worldwide extension.",
                  LEFT, y, size=10, color=PEACH, bold=True)
    doc.finish()
    doc.save()


if __name__ == "__main__":
    for font_name, filename in (
        ("Atlas", "Arial.ttf"),
        ("Atlas Bold", "Arial Bold.ttf"),
        ("Atlas Italic", "Arial Italic.ttf"),
    ):
        pdfmetrics.registerFont(TTFont(font_name, str(FONT_DIR / filename)))
    pdfmetrics.registerFontFamily("Atlas", normal="Atlas", bold="Atlas Bold", italic="Atlas Italic")
    proposal()
    plan()
