"""Serve the built Three.js app and verified local Gradio bundle on one port."""
import argparse
import os
from pathlib import Path

os.environ.setdefault("GRADIO_ANALYTICS_ENABLED", "False")

import gradio as gr
import uvicorn
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from space.app import create_demo


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--backend-only", action="store_true", help="Serve Gradio behind the Vite dev server")
    args = parser.parse_args()
    artifacts = Path(__file__).resolve().parents[1] / "artifacts"
    frontend = artifacts / "frontend"
    release = artifacts / "release" / "space"
    if not args.backend_only and not (frontend / "index.html").exists():
        parser.error("Build the local frontend with npm run build:local in web/")
    if not (release / "release.json").exists():
        parser.error("Run python -m tools.stage_release before starting the packaged app")
    demo = create_demo(release / "artifacts" / "world", manifest_path=release / "release.json")
    app = gr.mount_gradio_app(FastAPI(), demo, path="/space")
    if not args.backend_only:
        app.mount("/", StaticFiles(directory=frontend, html=True))
    uvicorn.run(app, host="127.0.0.1", port=args.port, timeout_graceful_shutdown=4)


if __name__ == "__main__":
    main()
