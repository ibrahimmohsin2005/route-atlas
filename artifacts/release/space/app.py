from os import getenv
from pathlib import Path

from space.app import create_demo


if __name__ == "__main__":
    root = Path(__file__).resolve().parent
    demo = create_demo(root / "artifacts" / "world", manifest_path=root / "release.json")
    host = "0.0.0.0" if getenv("SPACE_ID") else "127.0.0.1"
    demo.launch(server_name=getenv("GRADIO_SERVER_NAME", host))
