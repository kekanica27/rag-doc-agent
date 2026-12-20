"""
Run the app for the prompt tests: real models, temporary storage, the PDFs in evals/documents uploaded.

    npm run server   # from evals/; stop with Ctrl+C, which deletes the temporary storage

Set EVAL_PORT for both commands to use another port than 8001.

Your own documents and chats are not touched.
"""
import os
import sys
import tempfile
import threading
import time
from pathlib import Path

import httpx
import uvicorn

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.config import settings  # noqa: E402

PORT = int(os.environ.get("EVAL_PORT", 8001))
DOCUMENTS = Path(__file__).parent / "documents"


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="document-agent-evals-") as directory:
        storage = Path(directory)
        settings.chroma_persist_directory = storage / "chroma"
        settings.document_db_path = storage / "documents.db"
        settings.checkpoint_db_path = storage / "checkpoint.db"
        settings.uploads_directory = storage / "uploads"
        from app.main import app  # after the settings change, which the app reads at startup

        server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=PORT, log_level="warning"))
        thread = threading.Thread(target=server.run)
        thread.start()
        try:
            while not server.started:
                if not thread.is_alive():
                    sys.exit(f"The server did not start. Is port {PORT} free?")
                time.sleep(0.2)
            for path in sorted(DOCUMENTS.glob("*.pdf")):
                files = {"file": (path.name, path.read_bytes(), "application/pdf")}
                httpx.post(f"http://127.0.0.1:{PORT}/documents", files=files, timeout=300).raise_for_status()
            print(f"Ready on http://127.0.0.1:{PORT} with {settings.ollama_model}. Run the tests with: npm run eval", flush=True)
            while thread.is_alive():
                thread.join(0.5)
        except KeyboardInterrupt:
            pass
        finally:
            server.should_exit = True
            thread.join()


if __name__ == "__main__":
    main()
