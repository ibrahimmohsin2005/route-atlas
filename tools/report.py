"""Generate the course report from the verified release and real browser captures."""
import json
from pathlib import Path
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics as fonts
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.utils import simpleSplit

root = Path('artifacts/world')
m=json.loads((root/'metrics.json').read_text())
u=json.loads(Path('artifacts/usair-summary.json').read_text())
e=json.loads(Path('artifacts/evaluation.json').read_text())
assert m['run_id']=='28beba1ffd1eaeea' and u['split_count']==10, 'Update the analysis for this run'
assert e['source_run_id']==m['run_id'] and e['split_digest']==m['data_digest']
for name,file in [('R','Arial'),('B','Arial Bold'),('G','Georgia'),('H','Georgia Bold')]:
    fonts.registerFont(TTFont(name,'/System/Library/Fonts/Supplemental/'+file+'.ttf'))
W,H=A4
L=44
T=W-2*L
ink='#101F32'
muted='#485B70'
mint='#91F8D3'
peach='#FFB575'
teal='#006453'
copper='#914209'
white='#FFFFFF'
line='#CFDBDE'
c=Canvas('course/Route_Atlas_Report.pdf',pagesize=A4)
c.setTitle('Route Atlas | Finding missing links in an airport network')
c.setAuthor('Ibrahim Mohsin and Talha Zubair')
def rect(x,y,w,h,col):
    c.setFillColor(HexColor(col))
    c.rect(x,H-y-h,w,h,stroke=0,fill=1)
def tx(x,y,s,size=11,font='R',col=ink,right=False):
    c.setFillColor(HexColor(col))
    c.setFont(font,size)
    assert x+(-1 if right else 1)*fonts.stringWidth(s,font,size) <= W-8,s
    (c.drawRightString if right else c.drawString)(x,H-y,s)
def para(y,s,size=11.4,w=T,x=L,font='R',col=ink,lead=None):
    for t in simpleSplit(s,font,size,w):
        tx(x,y,t,size,font,col)
        y+=lead or size*1.45
    return y+6
def head(n,section,title,subtitle):
    c.showPage()
    c.bookmarkPage(str(n))
    c.addOutlineEntry(title,str(n))
    tx(L,41,'ROUTE ATLAS     /     '+section.upper(),9,'B',teal)
    tx(W-L,41,f'{n:02d}   /   10',9,'B',muted,True)
    rect(L,54,T,.8,line)
    tx(L,100,title,25,'H')
    para(128,subtitle,12.2,font='G',col=muted)
    rect(L,787,T,.8,line)
    tx(L,807,'Ibrahim Mohsin   /   Talha Zubair',9,'R',muted)
    tx(W-L,807,'Run  '+m['run_id'],9,'R',muted,True)
def sub(y,s):
    tx(L,y,s,15,'B',teal)
def block(y,title,s):
    sub(y,title)
    return para(y+23,s)
def table(y,headers,rows,widths,row=31,size=10.4):
    assert abs(sum(widths)-T)<.1
    x=L
    rect(L,y,T,29,ink)
    for i,h in enumerate(headers):
        tx(x+9,y+19,h,10,'B',white if i==0 else [mint,peach,white][i-1])
        x+=widths[i]
    y+=29
    for j,values in enumerate(rows):
        if j%2==0:rect(L,y,T,row,'#F0F5F5')
        x=L
        for i,v in enumerate(values):
            f='B' if i==0 else 'R'
            lines=simpleSplit(v,f,size,widths[i]-16)
            assert len(lines)*size*1.2<=row-4,(v,row)
            for k,s in enumerate(lines):
                tx(x+9,y+row/2+size*.34+(k-(len(lines)-1)/2)*size*1.25,s,size,f)
            x+=widths[i]
        y+=row
    rect(L,y,T,.6,line)
    return y
def photo(name,x,y,width):
    height=width*.625
    c.drawImage('docs/screens/route-'+name+'.png',x,H-y-height,width,height)
def check(y):
    print(c.getPageNumber(),'end',round(y))
    assert y<787
def caption(y,s):
    return para(y,s,9.4,col=muted)

rect(0,0,W,H,'#000000')
tx(L,51,'MACHINE LEARNING    /    GRAPH LINK PREDICTION',9,'B',mint)
tx(W-L,51,'01   /   10',9,'B','#B2C0CF',True)
tx(L,118,'Route Atlas',47,'H',white)
tx(L,156,'Finding missing links in an airport network',20,'G',white)
photo('desktop',0,178,W)
tx(L,592,'INTRODUCTION',10,'B',mint)
para(620,'Can a network of known nonstop services tell us which routes have been left out? We compare two graph models on the same airport pairs. WalkPool ranked routes more accurately. SEAL answered faster. Both struggled when an airport had no visible connections.',13,font='G',col=white,lead=20)
rect(L,735,T,.6,'#39454B')
tx(L,761,'Ibrahim Mohsin   /   24108162',11,'B',white)
tx(W-L,761,'Talha Zubair   /   24108188',11,'B',white,True)
tx(L,802,'Three.js rendering of the measured ORD–LHR comparison   ·   NASA Earth imagery [8]',9,'R','#B2C0CF')

head(2,'Paper comparison','Two ways to read a network','Each pair has a hidden answer. Both methods examine the routes that remain around the two airports, then assign a score to the missing connection.')
y=block(186,'SEAL learns the shape of a neighborhood [1]','Zhang and Chen ask whether a neural network can learn its own link heuristics. SEAL extracts a small graph around the endpoints. It gives each node a label based on its distances from the two roots. A graph neural network passes information between neighbors, orders their representations and classifies the resulting subgraph. A common neighbor can look different from a node reached through only one airport.')
y=block(y+15,'WalkPool measures how the candidate changes walks [2]','Pan, Shi and Dokmanić ask what standard graph pooling loses about paths and loops. Their model learns weights on edges and converts them to transition probabilities. It compares walks when the proposed edge is included and when it is omitted. For example, joining airports with a shared neighbor closes a triangle and can change three-step return probabilities.')
y=table(y+12,['Published method','SEAL  /  NeurIPS 2018','WalkPool  /  ICLR 2022'],[
('Main signal','Distances and learned local structure','Attention-weighted walks and changes in closed paths'),
('Shared test','USAir and seven other networks without node attributes','Reuses the same USAir split files for a paired comparison'),
('USAir ROC-AUC','97.09 ± 0.70% with latent features','98.68 ± 0.48% with distance labels'),
('Strength','Can learn local patterns without choosing one fixed heuristic','Directly measures changes in paths around the proposed edge'),
('Cost and risk','Neighborhoods grow quickly at hubs. Pooling keeps a limited set of nodes.','Multiple transition powers increase work. The cutoff limits path length.'),
('Model size','Depends on input features, layer widths and pooling settings.','Depends on the encoder, number of heads and maximum walk length.')],[105,197,T-302],44,10)
check(caption(y+21,'Published values come from Table 2 in each paper. Those tables do not give comparable checkpoint sizes or single-request timings. Page 6 measures both for the compact implementations on one machine.'))

head(3,'Experimental setup','What counts as a connection?','A positive example is a zero-stop route listed in either direction. An unlisted pair may still have had service outside the snapshot.')
y=block(188,'USAir provides the common paper benchmark [3, 4]','The original network contains 332 airports and 2,126 undirected links. We checked the ten published WalkPool splits against the SEAL network. Each split uses 1,914 observed links for training and 212 withheld positives for testing. Matching counts of unlisted pairs bring each test to 424 examples. We remove a training edge before building its own features.')
y=block(y+16,'A separate worldwide experiment powers the globe [5, 6]','The OpenFlights snapshot distributed through Kaggle contains 67,663 route rows. We repaired four city fields and recovered eight endpoints using unique codes. We excluded 11 rows with stops, 453 unresolved routes and one self-link. Merging 48,172 repeated or reversed entries left 19,026 distinct links among 3,283 airports. Carrier names stay with the historical record.')
y+=25
tx(L,y,'Allocation of the 19,026 distinct worldwide listings',11,'B')
for start,width,col,label in [(0,.60,ink,'11,416   /   reference'),(.6,.2,teal,'3,805   /   fit'),(.8,.2,copper,'3,805   /   test')]:
    rect(L+T*start,y+12,T*width-1,36,col)
    tx(L+T*start+10,y+34,label,10,'B',white)
y=caption(y+68,'The fitting pool includes validation. The chart counts positive examples only. Each fitting and test listing receives one distinct negative sampled from the same airport universe.')
y=block(y+15,'The worldwide graph stays frozen','Seed 42 fixes the split. We sample unordered airport pairs uniformly, excluding every known route. Training uses 6,468 examples and validation uses 1,142. The final 7,610 examples include 3,805 listings and 3,805 unlisted pairs. The reference graph contains neither fitting nor test pairs. Canonical IDs prevent a reversed route from crossing partitions.')
check(para(y+4,'A balanced sample helps compare methods, but a score of 0.90 cannot be read as a 90% chance of real-world service. This is a snapshot reconstruction task. Future schedules would require dated observations and a chronological evaluation.',11.4,font='G',col=teal))

head(4,'Methodology','A controlled comparison','We trained compact adaptations from scratch. Each model saw the same candidate pairs, visible graph and raw structural information within each experiment.')
y=block(186,'One shared input','We take the endpoints and at most 22 of their immediate neighbors. Common neighbors come first. We alternate between the remaining sides using a fixed ordering. The induced graph excludes the candidate in both directions. Degrees use log(1 + degree) on the visible and local graphs. The 24-node cap bounds work at hubs, but it can discard useful paths.')
y=table(y+13,['Implementation','SEAL','WalkPool'],[
('Representation','Double-radius labels capped at 16, plus the two degree features','Residual message passing over degrees and a valid-node indicator'),
('Readout','Four graph convolutions with 24, 24, 24 and 1 channels. SortPooling keeps up to 16 nodes for a 1D classifier.','One symmetric attention head. Walks of lengths 2 to 4 measure returns, crossings and graph trace changes.'),
('Loss','Binary cross-entropy on logits','Mean squared error on sigmoid scores'),
('Adaptation','Omits the optional latent embeddings in the paper’s Table 2 variant.','Uses degree inputs in place of distance labels. The paper defaults to two heads and walks up to length 7 [2, Table 6].')],[103,198,T-301],64,10.2)
y=block(y+30,'Training and selection','Both use AdamW with learning rate 0.002, weight decay 0.0001, batch size 128 and seed 42. USAir runs for 18 epochs on each split. Worldwide training stops after five epochs without better validation ROC-AUC, up to 18 epochs. The selected checkpoints came from epochs 3 and 6 for SEAL and WalkPool respectively.')
check(para(y+5,'We reloaded the checkpoints before scoring the test data. The worldwide service and the saved evaluation share a graph digest and run ID. A second independent training run on the same Mac reproduced all eleven prediction files byte for byte.',11.2,col=muted))

head(5,'Results   /   USAir','WalkPool led on all ten splits','ROC-AUC measures how often a randomly chosen listing ranks above a randomly chosen unlisted pair, giving half credit for ties. A constant score gives 0.50.')
names=['seal','walkpool']
y=table(180,['USAir ROC-AUC','SEAL','WalkPool'],[
('Published variants [1, 2]','97.09 ± 0.70%','98.68 ± 0.48%'),
('Compact models',*[f"{u[k]['roc_auc_mean']*100:.2f} ± {u[k]['roc_auc_std']*100:.2f}%" for k in names]),
('Difference in means','−0.05 percentage points','−0.55 percentage points')],[179,160,T-339],31)
y=caption(y+19,'The compact results show mean ± sample standard deviation across ten published partitions. Each model trains separately on every partition.')
y+=26
tx(L,y,'ROC-AUC by paired split',13,'B')
tx(W-L-110,y,'●  SEAL',10,'B',teal,True)
tx(W-L,y,'●  WalkPool',10,'B',copper,True)
y+=20
def xval(p):return L+54+(p-.955)*((T-70)/.035)
for t in range(96,100):
    x=xval(t/100)
    rect(x,y,.7,169,line)
    tx(x-12,y+185,str(t)+'%',9,'R',muted)
for i,(a,b) in enumerate(zip(*(u[k]['roc_auc_by_split'] for k in names))):
    yy=y+i*17+9
    tx(L,yy+3,f'Split {i+1}',9,'R',muted)
    rect(xval(a),yy-.75,xval(b)-xval(a),1.5,'#B3C4CA')
    for v,col in [(a,teal),(b,copper)]:
        c.setFillColor(HexColor(col))
        c.circle(xval(v),H-yy,3.6,stroke=0,fill=1)
y=block(y+220,'Why the figures differ','The compact WalkPool averaged 1.09 percentage points above the compact SEAL. The gap between the published variants is 1.59 points. Our one-hop cap, shorter walks and feature choices change which structures each model can observe. Fixed training budgets also differ from a paper-specific search.')
check(para(y+3,'These experiments cannot isolate which change caused the smaller gap. The splits draw from one underlying network, so the ten wins describe consistency on USAir. They do not establish that WalkPool wins on every network.',11.4,font='G',col=teal))

head(6,'Results   /   Worldwide','Accuracy, speed and size','WalkPool made 113 fewer errors across 7,610 held-out airport pairs. SEAL had a lower median inference time. Both models ran on one CPU thread.')
s,w=m['seal'],m['walkpool']
def row(label,key,fmt='.4f'):
    return (label,*(format(x[key],fmt) for x in (s,w)))
y=table(180,['Worldwide test','SEAL','WalkPool'],[
row('ROC-AUC','roc_auc'),row('Average precision','average_precision'),row('Accuracy','accuracy'),row('Precision','precision'),row('Recall','recall'),row('F1','f1'),
('True positives  /  negatives','3,341   /   3,624','3,412   /   3,666'),
('False positives  /  negatives','181   /   464','139   /   393')],[215,146,T-361],24)
y=caption(y+20,'At the 0.50 threshold, always predicting a listing gives 50% accuracy, 0.667 F1 and 0.50 ROC-AUC. WalkPool made 42 fewer false positive calls and missed 71 fewer listings than SEAL.')
y=table(y+9,['Local resource use','SEAL','WalkPool'],[
row('Trainable parameters','parameter_count',',d'),row('Checkpoint bytes','size_bytes',',d'),
row('Training time, seconds','training_seconds','.2f'),row('Median inference, ms','median_ms','.3f'),row('95th percentile, ms','p95_ms','.3f')],[215,146,T-361],24)
y=block(y+28,'Why fewer parameters can still mean more work','WalkPool stores fewer weights, yet evaluates powers of two transition matrices. Those repeated operations help explain why it can take longer than a larger classifier. Training times cover the fitting loop and depend on the number of epochs completed, eight for SEAL and eleven for WalkPool.')
check(caption(y+4,'Apple M5, macOS ARM64, Python 3.11.15 and PyTorch 2.16.0. After 10 warmups, we measured 100 single-pair requests. With feature extraction and both models, median time was 0.248 ms and p95 was 0.278 ms. Network, queueing and rendering time are excluded.'))

head(7,'Discussion','Where the models disagree','On 383 pairs the two verdicts differed. WalkPool was right in 248 of those cases and SEAL in 135. They agreed on 6,830 correct answers and 397 mistakes.')
photo('disagreement',L,175,304)
tx(L+323,202,'ISB   /   BWN',14,'B')
para(229,'Islamabad and Bandar Seri Begawan illustrate a split decision. SEAL scored 0.92 and WalkPool 0.10. No nonstop listing was present in the snapshot.',10.8,T-324,L+323)
para(329,'This example was chosen for disagreement.',10,T-324,L+323,'B',teal)
y=caption(383,'The live client requests both scores together. Reveal makes a separate lookup. Arc height identifies the model. The scores come from the API. The globe uses NASA imagery [8].')
y=table(y+8,['Test subset','SEAL','WalkPool'],[
('Nearby, both connected','0.8747 ROC-AUC','0.9285 ROC-AUC'),
('False listings among 117','50  /  117','38  /  117'),
('At least one isolated airport','0.7306 ROC-AUC','0.8228 ROC-AUC'),
('Listings found among 321','20  /  321','119  /  321')],[210,148,T-358],27)
y=block(y+30,'Nearby unlisted pairs expose false positives','Of 2,126 pairs within 1,500 km whose endpoints both have visible neighbors, 2,009 were listed. The remaining 117 unlisted pairs expose frequent false positives. The next page tests the same trained models against a balanced subset matched on distance and endpoint degree.')
check(para(y+2,'Among 1,276 pairs with at least one isolated endpoint, local walks and structural labels have little evidence to use. Even WalkPool missed 202 of 321 positives. These cases make a strong argument for showing uncertainty when coverage is sparse.',11.4,font='G',col=teal))

head(8,'Results   /   Supplementary evaluation','From detection to retrieval','The worldwide extensions compare heuristic baselines, test matched pairs and rank eligible destinations for sampled origins.')
hard=e['hard_negatives']
ranking=e['ranking']
repeat=e['repeated_training']
attributes=e['airport_attributes']

def paired(label, models, metric):
    return (label, *(f'{models[name][metric]:.4f}' for name in names))

seed_values=[repeat['models'][name]['roc_auc'] for name in names]
y=table(176,['Worldwide evaluation','SEAL','WalkPool'],[
    ('Three-seed mean ROC-AUC ± SD', *(f"{v['mean']:.4f} ± {v['std']:.4f}" for v in seed_values)),
    paired('Balanced-test Brier score',e['calibration'],'brier'),
    paired('Matched ROC-AUC',hard['models'],'roc_auc'),
    paired('Matched ROC-AUC with attributes',{name: attributes[name]['matched'] for name in names},'roc_auc'),
    paired('Destination mean reciprocal rank',ranking['models'],'mrr'),
    paired('Destination precision@10',ranking['models'],'precision_at_10'),
    paired('Destination recall@10',ranking['models'],'recall_at_10'),
    paired('Destination recall@20',ranking['models'],'recall_at_20'),
],[245,130,T-375],25)

y=block(y+27,'Matched pairs and all-destination ranking',
        f"Each of the {hard['pairs']:,} matched held-out pairs shares a reference neighbor. Listed and "
        f"unlisted counts are equal within distance and endpoint-degree bands. Missing archive entries "
        f"remain uncertain. For {ranking['origin_count']} sampled origins with held-out listings, both "
        f"models scored {sum(ranking['candidates_per_origin']):,} ordered candidates after excluding "
        f"reference and training pairs. Recall@20 is averaged by origin.")
heuristic=max(e['heuristics'].values(),key=lambda values: values['roc_auc'])
ablations=e['walkpool_ablations']
y=block(y+14,'Published precedents on the worldwide split',
        f"Among the five structural baselines drawn from SEAL [1], resource allocation led at "
        f"{heuristic['roc_auc']:.4f} ROC-AUC. A logistic ensemble of these five heuristics scored "
        f"{e['heuristic_ensemble']['matched']['roc_auc']:.4f} on matched pairs, between the two models. "
        f"Following WalkPool’s feature-group analysis [2], "
        f"retraining without node, link or graph walk features gave "
        f"{ablations['without_node']['roc_auc']:.4f}, {ablations['without_link']['roc_auc']:.4f} "
        f"and {ablations['without_graph']['roc_auc']:.4f} ROC-AUC, respectively.")
y=block(y+14,'Same models with measured airport attributes',
        f"Adding archive coordinates and elevation to both models gave full-test ROC-AUC of "
        f"{attributes['seal']['roc_auc']:.4f} for SEAL and "
        f"{attributes['walkpool']['roc_auc']:.4f} for WalkPool. The matched comparison uses the same "
        f"pairs as the original checkpoints. These single-seed variants measure retrospective link "
        f"recovery using the supplied catalog.")
check(caption(y+5,'Seeds vary initialization and validation selection within one graph split. The Brier score measures error on the balanced test sample. The evaluation JSON includes calibration bins with mean score, observed listed fraction and sample count.'))

head(9,'Local workflow and study limits','From a ranked list to evidence','Discover scores candidate destinations for one origin. Explain shows how both models respond to changes in the graph around a selected pair.')
photo('discovery',L,176,T/2-7)
photo('explain',L+T/2+7,176,T/2-7)
y=caption(348,'Captured views of destination ranking and pair explanation. Globe imagery from NASA [8].')
y=block(y+11,'Rank, reveal and inspect',
        'Discover scores all eligible airports with both saved checkpoints and returns up to 20 per model. '
        'Candidates exclude the origin, reference neighbors and fitting-pool pairs including validation. '
        'Ties use ascending airport IDs. Reveal checks the archive separately. WalkPool found 5 of Karachi’s '
        '12 hidden listings in its top 10. Its mean precision@10 across the 48 sampled origins was 12.7%.')
y=para(y+2,'Explain removes each visible undirected edge in the bounded masked subgraph in turn and rebuilds the model input. '
        'The reported delta is the original score minus the score after removal. A positive delta means the edge '
        'supported the score in this test. The result measures local sensitivity to one graph edit.')
y=block(y+10,'U.S. label holdout',
        'Removing all U.S.-incident fitting labels left 5,614 rows for fitting and validation. On the same 2,067 '
        'U.S.-incident test pairs, including 799 listings, ROC-AUC moved from 0.9710 to 0.9759 for SEAL and '
        '0.9864 to 0.9860 for WalkPool. The frozen graph retained 2,374 U.S.-incident reference edges. '
        'This transductive experiment tests reduced label coverage with U.S. structure still visible.')
check(block(y+10,'Uncertainty and interpretation',
        'Paired within-class row resampling gave 95% ROC-AUC intervals of 0.9638–0.9706 and 0.9786–0.9835 '
        'for SEAL and WalkPool. Shared airports can make these intervals too narrow. The test is balanced and '
        'historical. Its calibration diagnostics concern archive labels under that sampling design.'))

head(10,'Conclusion and references','Choosing a model for this task','For ranking missing links in these two networks, WalkPool is the stronger choice. For the lowest measured CPU latency per prediction, SEAL has the advantage.')
y=block(184,'What the demonstration establishes','The locally staged Gradio API exposes six calls. /pairs loads the catalog and benchmark, /compare scores a pair, and /reveal checks the historical listing. /discover returns rankings, /recover checks ranked candidates, and /explain measures edge sensitivity. The Three.js client was verified locally. The model repositories, Space and website await publication.')
y=para(y+1,'The most important limitation is the definition of a negative. Absence from an incomplete historical record cannot prove that a route never operated. The experiment measures recovery of that record.',11.5,font='G',col=teal)
sub(y+18,'References and source material')
y+=42
for i,(label,source,url) in enumerate([
('Zhang, M. and Chen, Y. (2018). Link Prediction Based on Graph Neural Networks.','NeurIPS 31, Table 2.','https://proceedings.neurips.cc/paper/2018/file/53f0d7c537d99b3824f0f99d62ea2428-Paper.pdf'),
('Pan, L., Shi, C. and Dokmanić, I. (2022). Neural Link Prediction with Walk Pooling.','ICLR, §4.1 and Tables 2 and 6.','https://openreview.net/forum?id=CCu6RcUMwK0'),
('Zhang et al. SEAL reference implementation and USAir network.','GitHub, commit ca1f019.','https://github.com/muhanzhang/SEAL/tree/ca1f019a15fb0c21796042165b4e6bee73981dd3'),
('Shi et al. WalkPooling implementation and ten USAir split files.','GitHub, commit df01cfc.','https://github.com/DaDaCheng/WalkPooling/tree/df01cfc293e429d09ad51f83bc831f3ca9ff098c/data/splitted'),
('Arbaz Mohammad. World Airports and Airlines Datasets.','Kaggle distribution of historical OpenFlights data.','https://www.kaggle.com/datasets/arbazmohammad/world-airports-and-airlines-datasets'),
('OpenFlights. Airport, airline and route databases.','Data definitions and attribution, ODbL 1.0.','https://openflights.org/data.php'),
('OurAirports. Airport and runway downloads.','Airport names, coordinates and runway lengths.','https://ourairports.com/data/'),
('NASA Earth Observatory and Goddard Space Flight Center.','Blue Marble, Black Marble 2016 and cloud composites. Full credits in web/public/earth/ATTRIBUTION.md.','https://science.nasa.gov/earth/earth-observatory/earth-at-night/maps/'),
('EOX IT Services GmbH. Sentinel-2 cloudless 2024.','Modified Copernicus Sentinel data, CC BY-NC-SA 4.0.','https://cloudless.eox.at/')
],1):
    tx(L,y,f'[{i}]',10,'B',teal)
    tx(L+25,y,label,10,'B')
    tx(L+25,y+13,source,9.3,'R',muted)
    c.linkURL(url,(L,H-y-15,W-L,H-y+11),relative=0)
    y+=35
check(caption(y+5,'Select a reference to open its source. The project README credits the software libraries and development tools. The training notebook and paired predictions accompany the local package.'))
c.save()
