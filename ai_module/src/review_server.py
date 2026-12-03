"""
Multi-Page Dynamic Judge Review Web Server for Mallakhamb Video Assessment.

Routes:
  GET  /                               -> Upload video & list user-analyzed reviews
  GET  /review/<id>                    -> Page 1 of review: Video & Highlighted Moments
  GET  /review/<id>/observations       -> Page 2 of review: Movement ID, Body & Execution Cues
  GET  /review/<id>/decision           -> Page 3 of review: Quality, Limitations & Judge Decision
  GET  /media/<id>/<filename>          -> Byte-range video streaming
  POST /api/analyze                    -> Dynamically analyze any uploaded video
  POST /api/judge-decision             -> Persist judge decision & notes
  DELETE /api/reviews/<id>             -> Remove an uploaded review
"""

from __future__ import annotations

import json
import mimetypes
import re
import shutil
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

from dynamic_pipeline import DYNAMIC_REVIEWS_DIR, analyze_uploaded_video, load_cop_data
from judge_pages import (
    render_decision_page,
    render_observations_page,
    render_upload_page,
    render_video_page,
)


SAFE_ID_RE = re.compile(r"^[A-Za-z0-9_-]+$")


def _list_dynamic_reviews() -> list[dict]:
    """Load only user-uploaded dynamic reviews sorted newest-first."""
    if not DYNAMIC_REVIEWS_DIR.exists():
        return []
    items = []
    for folder in sorted(DYNAMIC_REVIEWS_DIR.iterdir(), reverse=True):
        if not folder.is_dir():
            continue
        review_file = folder / "judge_review.json"
        if review_file.exists():
            try:
                with open(review_file, "r", encoding="utf-8") as f:
                    items.append(json.load(f))
            except Exception:
                continue
    return items


def _load_review(review_id: str) -> dict | None:
    if not SAFE_ID_RE.fullmatch(review_id):
        return None
    review_file = DYNAMIC_REVIEWS_DIR / review_id / "judge_review.json"
    if not review_file.exists():
        return None
    with open(review_file, "r", encoding="utf-8") as f:
        return json.load(f)


class DynamicReviewHandler(BaseHTTPRequestHandler):
    """HTTP handler for the multi-page Mallakhamb judge review app."""

    def _send_html(self, content: str, status: int = HTTPStatus.OK) -> None:
        data = content.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _send_json(self, payload: dict, status: int = HTTPStatus.OK) -> None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _serve_video(self, file_path: Path) -> None:
        if not file_path.is_file():
            self.send_error(HTTPStatus.NOT_FOUND, "Video not found")
            return

        file_size = file_path.stat().st_size
        ctype, _ = mimetypes.guess_type(str(file_path))
        content_type = ctype or "video/mp4"
        range_header = self.headers.get("Range")

        if range_header:
            match = re.match(r"bytes=(\d+)-(\d*)", range_header)
            if match:
                start = int(match.group(1))
                end = int(match.group(2)) if match.group(2) else file_size - 1
                end = min(end, file_size - 1)
                if start >= file_size or start > end:
                    self.send_error(HTTPStatus.REQUESTED_RANGE_NOT_SATISFIABLE)
                    return
                length = end - start + 1
                self.send_response(HTTPStatus.PARTIAL_CONTENT)
                self.send_header("Content-Type", content_type)
                self.send_header("Accept-Ranges", "bytes")
                self.send_header("Content-Range", f"bytes {start}-{end}/{file_size}")
                self.send_header("Content-Length", str(length))
                self.end_headers()
                with open(file_path, "rb") as f:
                    f.seek(start)
                    remaining = length
                    while remaining > 0:
                        chunk = f.read(min(65536, remaining))
                        if not chunk:
                            break
                        self.wfile.write(chunk)
                        remaining -= len(chunk)
                return

        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", content_type)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(file_size))
        self.end_headers()
        with open(file_path, "rb") as f:
            while True:
                chunk = f.read(65536)
                if not chunk:
                    break
                self.wfile.write(chunk)

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = unquote(parsed.path).rstrip("/") or "/"

        if path == "/":
            cop_data = load_cop_data()
            reviews = _list_dynamic_reviews()
            self._send_html(render_upload_page(cop_data, reviews))
            return

        # Media streaming: /media/<review_id>/<filename>
        if path.startswith("/media/"):
            parts = path.split("/", 3)
            if len(parts) == 4:
                _, _, rid, fname = parts
                if SAFE_ID_RE.fullmatch(rid):
                    safe_name = Path(fname).name
                    self._serve_video(DYNAMIC_REVIEWS_DIR / rid / safe_name)
                    return
            self.send_error(HTTPStatus.NOT_FOUND)
            return

        # Review pages: /review/<id>, /review/<id>/observations, /review/<id>/decision
        if path.startswith("/review/"):
            parts = [p for p in path.split("/") if p]
            if len(parts) in (2, 3):
                rid = parts[1]
                subpage = parts[2] if len(parts) == 3 else "video"
                review = _load_review(rid)
                if review is None:
                    self._send_html(
                        "<h2>Review not found</h2><p><a href='/'>Return to Upload Page</a></p>",
                        status=HTTPStatus.NOT_FOUND,
                    )
                    return
                if subpage == "video":
                    self._send_html(render_video_page(review))
                    return
                if subpage == "observations":
                    self._send_html(render_observations_page(review))
                    return
                if subpage == "decision":
                    self._send_html(render_decision_page(review))
                    return

        self.send_error(HTTPStatus.NOT_FOUND)

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        path = unquote(parsed.path)

        if path == "/api/analyze":
            content_length = int(self.headers.get("Content-Length", "0"))
            if content_length <= 0:
                self._send_json({"ok": False, "error": "Empty video upload."}, status=HTTPStatus.BAD_REQUEST)
                return

            video_bytes = self.rfile.read(content_length)
            qs = parse_qs(parsed.query)
            filename = (qs.get("filename") or ["uploaded_video.mp4"])[0]
            apparatus = (qs.get("apparatus") or ["rope"])[0]
            action = (qs.get("action") or ["auto"])[0]
            declared = (qs.get("declared_element") or [""])[0]

            try:
                review = analyze_uploaded_video(
                    video_bytes=video_bytes,
                    original_filename=filename,
                    apparatus=apparatus,
                    action=action,
                    declared_element=declared,
                )
                self._send_json({"ok": True, "review_id": review["video_id"]})
            except Exception as exc:
                self._send_json({"ok": False, "error": str(exc)}, status=HTTPStatus.INTERNAL_SERVER_ERROR)
            return

        if path == "/api/judge-decision":
            content_length = int(self.headers.get("Content-Length", "0"))
            body = self.rfile.read(content_length)
            try:
                payload = json.loads(body.decode("utf-8"))
            except Exception:
                self._send_json({"ok": False, "error": "Invalid JSON"}, status=HTTPStatus.BAD_REQUEST)
                return

            rid = str(payload.get("video_id", "")).strip()
            if not SAFE_ID_RE.fullmatch(rid):
                self._send_json({"ok": False, "error": "Invalid review ID"}, status=HTTPStatus.BAD_REQUEST)
                return

            review_file = DYNAMIC_REVIEWS_DIR / rid / "judge_review.json"
            if not review_file.exists():
                self._send_json({"ok": False, "error": "Review not found"}, status=HTTPStatus.NOT_FOUND)
                return

            decision = {
                "status": str(payload.get("status") or "Pending"),
                "confirmed_element": payload.get("confirmed_element"),
                "comments": payload.get("comments"),
            }

            with open(review_file, "r", encoding="utf-8") as f:
                review_data = json.load(f)
            review_data.setdefault("human_review", {})["decision"] = decision
            with open(review_file, "w", encoding="utf-8") as f:
                json.dump(review_data, f, indent=4, ensure_ascii=False)

            tech_file = DYNAMIC_REVIEWS_DIR / rid / "research" / "technical_assessment.json"
            if tech_file.exists():
                with open(tech_file, "r", encoding="utf-8") as tf:
                    tech_data = json.load(tf)
                tech_data["judge_verification"] = {
                    "status": decision["status"],
                    "final_decision": decision["confirmed_element"],
                    "comments": decision["comments"],
                }
                with open(tech_file, "w", encoding="utf-8") as tf:
                    json.dump(tech_data, tf, indent=4, ensure_ascii=False)

            self._send_json({"ok": True, "video_id": rid})
            return

        self.send_error(HTTPStatus.NOT_FOUND)

    def do_DELETE(self) -> None:
        parsed = urlparse(self.path)
        path = unquote(parsed.path)
        if path.startswith("/api/reviews/"):
            rid = path.split("/api/reviews/", 1)[1].strip("/")
            if SAFE_ID_RE.fullmatch(rid):
                target = DYNAMIC_REVIEWS_DIR / rid
                if target.exists() and target.is_dir():
                    shutil.rmtree(target)
                    self._send_json({"ok": True})
                    return
        self._send_json({"ok": False, "error": "Not found"}, status=HTTPStatus.NOT_FOUND)


def run_server(host: str = "127.0.0.1", port: int = 8080) -> None:
    """Start the multi-page Mallakhamb Judge Review server."""
    DYNAMIC_REVIEWS_DIR.mkdir(parents=True, exist_ok=True)
    server = ThreadingHTTPServer((host, port), DynamicReviewHandler)
    print("\nMallakhamb Dynamic Judge Review Web App")
    print("=" * 55)
    print(f"Open in browser: http://{host}:{port}/")
    print("Upload any Mallakhamb video to review it across multiple pages.")
    print("Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServer stopped.")
    finally:
        server.server_close()


if __name__ == "__main__":
    run_server()
