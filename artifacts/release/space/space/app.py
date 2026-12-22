"""Gradio browser interface and JSON endpoints for Route Atlas."""

from hashlib import sha256
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory

import gradio as gr

from space.service import load_service


MODEL_LABELS = {"seal": "SEAL", "walkpool": "WalkPool"}
RELEASE_FILES = ("seal.pt", "walkpool.pt", "catalog.json", "answers.json", "metrics.json")


def _load_staged_service(artifact_dir, manifest_path):
    manifest = json.loads(Path(manifest_path).read_text(encoding="utf-8"))
    hashes = manifest["sha256"]
    pins = manifest["hub_models"]
    if set(hashes) != set(RELEASE_FILES) or (pins and set(pins) != set(MODEL_LABELS)):
        raise ValueError("Invalid release manifest")
    with TemporaryDirectory(prefix="route-atlas-") as directory:
        local = Path(directory)
        for filename in RELEASE_FILES:
            source = Path(artifact_dir) / filename
            pin = pins.get(Path(filename).stem)
            if pin is not None:
                from huggingface_hub import hf_hub_download

                if not re.fullmatch(r"[0-9a-f]{40}", pin["revision"]):
                    raise ValueError("Hub model revisions must be full commit hashes")
                source = Path(hf_hub_download(
                    repo_id=pin["repo_id"], filename=filename, revision=pin["revision"], token=False,
                ))
            contents = source.read_bytes()
            if sha256(contents).hexdigest() != hashes[filename]:
                raise ValueError(f"Release checksum mismatch for {filename}")
            (local / filename).write_bytes(contents)
        service, reveal = load_service(local)
    if service.run_id != manifest["run_id"]:
        raise ValueError("Release manifest and artifact run IDs differ")
    return service, reveal


def _airport_label(airport):
    return f"{airport['code']} · {airport['city']} · {airport['country']}"


def _model_summary(name, model):
    score = f"{model['score']:.4f}"
    if (float(score) >= 0.5) != model["label"]:
        score = str(model["score"])
    verdict = "Listed" if model["label"] else "Unlisted"
    return f"**{MODEL_LABELS[name]}** · {verdict} · {score} · {model['inference_ms']:.3f} ms"


def create_demo(artifact_dir="artifacts/world", *, manifest_path=None):
    if manifest_path is None:
        service, reveal = load_service(artifact_dir)
    else:
        service, reveal = _load_staged_service(artifact_dir, manifest_path)
    airport_choices = {
        entry["id"]: (_airport_label(entry), entry["id"])
        for entry in service.catalog["airports"]
    }
    choices = sorted(airport_choices.values())
    initial_first, initial_second = service.catalog["pairs"][0]

    def destinations(first):
        return [choice for choice in choices if choice[1] != first]

    def get_catalog():
        return service.catalog

    def compare_pair(first: int, second: int):
        try:
            return service.compare(first, second)
        except ValueError as error:
            raise gr.Error(str(error)) from error

    def reveal_pair(first: int, second: int):
        try:
            return reveal(first, second)
        except ValueError as error:
            raise gr.Error(str(error)) from error

    def discover_origin(first: int):
        try:
            return service.discover(first)
        except ValueError as error:
            raise gr.Error(str(error)) from error

    def recover_origin(first: int):
        try:
            return service.recover(first)
        except ValueError as error:
            raise gr.Error(str(error)) from error

    def explain_pair(first: int, second: int):
        try:
            return service.explain(first, second)
        except ValueError as error:
            raise gr.Error(str(error)) from error

    def compare_from_ui(first, second):
        result = compare_pair(first, second)
        summaries = [_model_summary(name, result["models"][name]) for name in MODEL_LABELS]
        scope = "Held-out benchmark pair" if tuple(result["pair"]) in service.pairs else "Exploratory pair"
        return *summaries, scope, "", gr.Button(interactive=True), result

    def reveal_from_ui(first, second, result):
        if result is None or tuple(result["pair"]) != tuple(sorted((first, second))):
            raise gr.Error("Compare the selected pair before revealing the historical record.")
        record = reveal_pair(first, second)
        if record["listed"]:
            carrier_names = ", ".join(record["carriers"])
            summary = "**Nonstop route listed.**"
            if carrier_names:
                summary += f" Carriers recorded in the snapshot · {carrier_names}."
        else:
            summary = "**No nonstop listing in this snapshot.**"
        outcomes = [
            f"{MODEL_LABELS[name]} {'correct' if model['label'] == record['listed'] else 'incorrect'}"
            for name, model in result["models"].items()
        ]
        return f"{summary}\n\n{' · '.join(outcomes)}"

    def reset():
        return "", "", "", "", gr.Button(interactive=False), None

    def change_origin(first, second):
        return gr.Dropdown(choices=destinations(first), value=None if second == first else second), *reset()

    with gr.Blocks(title="Route Atlas", analytics_enabled=False) as demo:
        gr.Markdown("# Route Atlas\nWas a nonstop route between these airports listed in the historical snapshot?")
        with gr.Row():
            origin = gr.Dropdown(
                choices, value=initial_first, label="First airport",
            )
            destination = gr.Dropdown(destinations(initial_first), value=initial_second, label="Second airport")
        with gr.Row():
            compare_button = gr.Button("Compare models", variant="primary")
            reveal_button = gr.Button("Reveal historical record", interactive=False)
        with gr.Row():
            seal_result = gr.Markdown()
            walkpool_result = gr.Markdown()
        pair_scope = gr.Markdown()
        record_result = gr.Markdown()
        comparison = gr.State()

        metrics = service.catalog["metrics"]
        with gr.Accordion("Held-out benchmark", open=False):
            gr.Markdown(
                f"**{len(service.catalog['pairs']):,} airport pairs** · Run `{service.run_id}`\n\n"
                "| Model | ROC AUC | Average precision | F1 | p95 model latency |\n"
                "| --- | ---: | ---: | ---: | ---: |\n"
                + "\n".join(
                    f"| {label} | {metrics[name]['roc_auc']:.3f} | "
                    f"{metrics[name]['average_precision']:.3f} | {metrics[name]['f1']:.3f} | "
                    f"{metrics[name]['p95_ms']:.3f} ms |"
                    for name, label in MODEL_LABELS.items()
                )
            )

        ui_outputs = [seal_result, walkpool_result, pair_scope, record_result, reveal_button, comparison]
        compare_event = compare_button.click(
            compare_from_ui, [origin, destination], ui_outputs, api_visibility="private",
        )
        reveal_event = reveal_button.click(
            reveal_from_ui, [origin, destination, comparison], record_result, api_visibility="private",
        )
        origin.input(
            change_origin, [origin, destination], [destination, *ui_outputs],
            api_visibility="private", cancels=[compare_event, reveal_event],
        )
        destination.input(
            reset, outputs=ui_outputs, api_visibility="private",
            cancels=[compare_event, reveal_event],
        )

        first_id = gr.Number(label="First airport ID", visible=False)
        second_id = gr.Number(label="Second airport ID", visible=False)
        json_response = gr.JSON(visible=False)
        gr.Button("API catalog", visible=False).click(
            get_catalog, outputs=json_response, api_name="pairs",
            api_description="Return all airports, held-out airport pairs, and measured model metrics.",
        )
        gr.Button("API comparison", visible=False).click(
            compare_pair, [first_id, second_id], json_response, api_name="compare", preprocess=False,
            api_description="Score both models for any two distinct catalog airport IDs.",
        )
        gr.Button("API reveal", visible=False).click(
            reveal_pair, [first_id, second_id], json_response, api_name="reveal", preprocess=False,
            api_description="Check whether the pair appears in the historical route listing.",
        )
        gr.Button("API discovery", visible=False).click(
            discover_origin, first_id, json_response, api_name="discover", preprocess=False,
            api_description="Rank up to twenty destinations per model for a catalog airport.",
        )
        gr.Button("API recovery", visible=False).click(
            recover_origin, first_id, json_response, api_name="recover", preprocess=False,
            api_description="Reveal historical listings for the ranked destinations.",
        )
        gr.Button("API explanation", visible=False).click(
            explain_pair, [first_id, second_id], json_response, api_name="explain", preprocess=False,
            api_description="Return the bounded model input and scores' edge-removal sensitivity.",
        )
    return demo


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1] / "artifacts" / "world"
    create_demo(root).launch()
