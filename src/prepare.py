"""Recreate the shared data for both link predictors. Run from the project root."""
import argparse
import csv
import hashlib
import io
import json
import random
import subprocess
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

from scipy.io import loadmat

RAW = Path("data/raw")
FILES = {
    "airports.zip": "https://www.kaggle.com/api/v1/datasets/download/arbazmohammad/world-airports-and-airlines-datasets",
    "USAir.mat": "https://raw.githubusercontent.com/muhanzhang/SEAL/ca1f019a15fb0c21796042165b4e6bee73981dd3/Python/data/USAir.mat",
    **{f"USAir_split_{n}.mat": f"https://raw.githubusercontent.com/DaDaCheng/WalkPooling/df01cfc293e429d09ad51f83bc831f3ca9ff098c/data/splitted/USAir_split_{n}.mat" for n in range(1,11)},
    "airports.csv": "https://ourairports.com/data/airports.csv",
    "runways.csv": "https://ourairports.com/data/runways.csv",
}


def write(name, data):
    Path("data", name + ".json").write_text(json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(",", ":")))


def check(rows, positives, *, fixed=True):
    ref = set(map(tuple, rows["reference"]))
    seen = set()
    for group in ["train", "test"]:
        for a, b, y in rows[group]:
            edge = (a, b)
            assert a < b and edge not in seen and (edge in positives) == bool(y)
            if fixed or group == "test":
                assert edge not in ref
            seen.add(edge)
    assert ref.issubset(positives) and positives.issubset(ref | seen)


def usair():
    mat = loadmat(RAW / "USAir.mat")["net"]
    positives = {(int(a)+1, int(b)+1) for a,b in zip(*mat.nonzero()) if a < b}
    for i in range(10):
        split = loadmat(RAW / f"USAir_split_{i+1}.mat")
        data = {"reference": sorted([sorted(pair) for pair in split["train_pos"].tolist()])}
        for group in ["train", "test"]:
            data[group] = [sorted(pair)+[label] for sign,label in [("pos",1),("neg",0)] for pair in split[group+"_"+sign].tolist()]
        check(data, positives, fixed=False)
        write("usair" + (f"-{i}" if i else ""), data)


def text(value):
    return "" if value.strip() in ("", "-", r"\N") else value.strip()


def parse(airports, airlines, routes):
    stats = Counter()
    by_id, codes = {}, defaultdict(set)
    names = {r[0]:text(r[1]) for r in airlines}
    for row in airports:
        if len(row) == 13:  # four unquoted commas in the city field
            row[2:4] = [",".join(row[2:4])]
            stats["repaired_city"] += 1
        key, name, city, country, iata, icao, lat, lon, elevation, _, _, tz = map(text, row)
        try:
            key, lat, lon = int(key), float(lat), float(lon)
            if not (-90 <= lat <= 90 and -180 <= lon <= 180):
                raise ValueError
        except ValueError:
            stats["invalid_airport"] += 1
            continue
        by_id[key] = dict(id=key, code=iata or icao or str(key), city=city or name, name=name,
                          country=country, lat=lat, lon=lon, icao=icao, timezone=tz,
                          elevation_ft=int(elevation) if elevation.lstrip("-").isdigit() else None)
        for code in (iata,icao):
            if code:
                codes[code].add(key)

    def resolve(code, key):
        if key.isdigit() and int(key) in by_id:
            return int(key)
        if len(codes[code]) == 1:
            stats["recovered_endpoint"] += 1
            return next(iter(codes[code]))
        return None

    positives = defaultdict(set)
    for _, airline, src, a, dest, b, _, stops, _ in routes:
        stats["input_rows"] += 1
        if stops != "0":
            stats["with_stops"] += 1
            continue
        a,b = resolve(src,a), resolve(dest,b)
        if None in (a,b):
            stats["unresolved"] += 1
        elif a == b:
            stats["self_link"] += 1
        else:
            pair = tuple(sorted((a,b)))
            if pair in positives:
                stats["merged"] += 1
            carriers = positives[pair]
            if names.get(airline):
                carriers.add(names[airline])
    return by_id, positives, stats


def read_world_archive():
    with zipfile.ZipFile(RAW / "airports.zip") as z:
        def rows(filename):
            return csv.reader(io.StringIO(z.read(filename).decode("utf-8")))
        return parse(rows("airports_mod.dat"), rows("Final_airlines"), rows("routes.dat"))


def world():
    by_id, positives, stats = read_world_archive()
    # Use the same airport universe for both classes. Exclude airports with no observed services.
    eligible = sorted({node for pair in positives for node in pair})
    rng = random.Random(42)
    pos = sorted(positives)
    rng.shuffle(pos)
    n = len(pos)//5
    negatives = {}
    while len(negatives) < 2*n:
        pair = tuple(sorted(rng.sample(eligible, 2)))
        if pair not in positives:
            negatives[pair] = None
    neg = list(negatives)
    data = {"airports":[by_id[x] for x in eligible],"reference":pos[2*n:]}
    for group, start in [("train",0),("test",n)]:
        part = [[a,b,y] for pairs,y in [(pos,1),(neg,0)] for a,b in pairs[start:start+n]]
        rng.shuffle(part)
        data[group] = part
    check(data, set(positives))
    stats.update(airports=len(eligible), unique_links=len(pos), train=len(data["train"]), test=len(data["test"]))
    print(dict(stats))
    write("audit", stats)
    write("world",data)
    write("records",{f"{a}-{b}":sorted(positives[(a,b)]) for a,b,y in data["test"] if y})


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--download",action="store_true")
    args = parser.parse_args()
    RAW.mkdir(parents=True,exist_ok=True)
    hashes = {}
    for name,url in FILES.items():
        path = RAW / name
        if args.download and not path.exists():
            subprocess.run(["curl","--retry","3","-fLsS",url,"-o",str(path)+".part"],check=True)
            Path(str(path)+".part").replace(path)
        hashes[name] = hashlib.sha256(path.read_bytes()).hexdigest()
    for name, digest in json.loads(Path("docs/input-hashes.json").read_text()).items():
        if hashes[name] != digest and name.endswith((".zip",".mat")):
            raise ValueError(f"{name} has changed. Verify its origin before retraining.")
    write("hashes",hashes)
    usair()
    world()


if __name__ == "__main__":
    main()
