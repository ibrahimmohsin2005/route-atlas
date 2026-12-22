"""Make the serving bundle from a verified completed training run."""
import csv
import json
from collections import defaultdict
from hashlib import sha256
from math import cos, radians, hypot
from pathlib import Path

from src.prepare import RAW, read_world_archive


def airport_details(airports):
    # ICAO codes have changed over time. Don't attach a runway from a distant airport.
    runways = defaultdict(list)
    with (RAW / "runways.csv").open() as file:
        for row in csv.DictReader(file):
            if row["closed"] == "0" and row["length_ft"].isdigit() and row["le_ident"] != "H1":
                runways[row["airport_ref"]].append(int(row["length_ft"]))
    locations = defaultdict(list)
    with (RAW / "airports.csv").open() as file:
        for row in csv.DictReader(file):
            if row["type"] == "closed":
                continue
            for key in {row["icao_code"],row["iata_code"]} - {""}:
                locations[key].append(row)
    for airport in airports:
        for key in (airport["icao"], airport["code"]):
            nearby = [entry for entry in locations[key] if hypot(
                float(entry["latitude_deg"]) - airport["lat"],
                (float(entry["longitude_deg"]) - airport["lon"])*cos(radians(airport["lat"]))
            ) < 0.06]
            if len(nearby) != 1:
                continue
            place = nearby[0]
            airport["name"] = place["name"]
            airport["lat"] = float(place["latitude_deg"])
            airport["lon"] = float(place["longitude_deg"])
            lengths = runways[place["id"]]
            if lengths:
                airport["runways"] = len(lengths)
                airport["longest_m"] = round(max(lengths)*0.3048)
            break


def export():
    root = Path("artifacts/world")
    metrics = json.loads((root/"metrics.json").read_text())
    raw = Path("data/world.json").read_bytes()
    if sha256(raw).hexdigest() != metrics["data_digest"]:
        raise ValueError("The dataset and the measured run do not match")
    world = json.loads(raw)
    records = json.loads(Path("data/records.json").read_text())
    if set(records) != {f"{a}-{b}" for a,b,label in world["test"] if label}:
        raise ValueError("Record mismatch")
    _, archive_positives, _ = read_world_archive()
    measured_positives = {tuple(edge) for edge in world["reference"]}
    measured_positives.update((a, b) for split in ("train", "test") for a, b, label in world[split] if label)
    historical_records = {f"{a}-{b}": sorted(carriers)
                          for (a, b), carriers in sorted(archive_positives.items())}
    if (set(archive_positives) != measured_positives
            or any(historical_records[key] != carriers for key, carriers in records.items())):
        raise ValueError("Historical archive and measured dataset do not match")
    predictions = json.loads((root/"predictions.json").read_text())
    disagreements = []
    for row, expected in zip(predictions, world["test"], strict=True):
        pair = [row["source"], row["target"]]
        if pair + [row["label"]] != expected:
            raise ValueError("Predictions and test partition do not match")
        if (row["seal"] >= metrics["threshold"]) != (row["walkpool"] >= metrics["threshold"]):
            disagreements.append(pair)
    airport_details(world["airports"])
    catalog = dict(run_id=metrics["run_id"], airports=world["airports"],
                   disagreement_pairs=sorted(disagreements),
                   pairs=sorted([a,b] for a,b,_ in world["test"]), reference=world["reference"],
                   train_pairs=sorted([a,b] for a,b,_ in world["train"]))
    answers = dict(run_id=metrics["run_id"], records=records, historical_records=historical_records)
    for name, payload in [("catalog", catalog), ("answers", answers)]:
        (root/f"{name}.json").write_text(json.dumps(payload, ensure_ascii=False, separators=(",",":")))


if __name__ == "__main__":
    export()
