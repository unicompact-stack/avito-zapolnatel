#!/usr/bin/env python3
"""
server.py — API-сервер для Avito-заполнятора
Запуск: python server.py
Откроется на http://localhost:8080
"""
import json
import sys
import tempfile
from http.server import HTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlparse, parse_qs

BASE_DIR = Path(__file__).parent
CODE_DIR = BASE_DIR / "code"

# Import generator functions
sys.path.insert(0, str(CODE_DIR))
from avito_generator import generate, format_output, save_output, parse_photo
from avito_images import search_and_download, generate_image, IMAGES_DIR
from avito_checker import parse_avito_listing


class AvitoHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(BASE_DIR), **kwargs)

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        params = parse_qs(parsed.query)

        if path == "/api/generate":
            self._handle_generate(params)
        elif path == "/api/images":
            self._handle_images(params)
        elif path == "/" or path == "":
            self.path = "/app.html"
            super().do_GET()
        else:
            super().do_GET()

    def do_POST(self):
        parsed = urlparse(self.path)
        path = parsed.path

        if path == "/api/generate":
            length = int(self.headers.get("Content-Length", 0))
            body = json.loads(self.rfile.read(length)) if length else {}
            self._handle_generate({k: [v] for k, v in body.items()})
        elif path == "/api/parse-photo":
            self._handle_parse_photo()
        elif path == "/api/parse-url":
            length = int(self.headers.get("Content-Length", 0))
            body = json.loads(self.rfile.read(length)) if length else {}
            self._handle_parse_url(body)
        else:
            self.send_error(404)

    def _handle_parse_url(self, body):
        url = body.get("url", "")
        if not url:
            self._json({"error": "url is required"}, 400)
            return

        if "avito.ru" not in url:
            self._json({"error": "Только ссылки на Авито"}, 400)
            return

        try:
            result = parse_avito_listing(url)
            self._json(result)
        except Exception as e:
            self._json({"error": str(e)}, 500)

    def _handle_parse_photo(self):
        content_type = self.headers.get("Content-Type", "")
        if "multipart/form-data" not in content_type:
            self._json({"error": "Expected multipart/form-data"}, 400)
            return

        # Read multipart data
        boundary = content_type.split("boundary=")[1].encode()
        content_length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(content_length)

        # Extract file from multipart
        parts = body.split(b"--" + boundary)
        for part in parts:
            if b"filename=" in part:
                # Get filename
                header_end = part.find(b"\r\n\r\n")
                if header_end == -1:
                    continue
                header = part[:header_end].decode(errors="ignore")
                filename = "upload.jpg"
                for token in header.split(";"):
                    if "filename=" in token:
                        filename = token.split("filename=")[1].strip('" \r\n')
                        break

                # Get file data
                file_data = part[header_end + 4:]
                if file_data.endswith(b"\r\n"):
                    file_data = file_data[:-2]

                # Save to temp file
                suffix = Path(filename).suffix or ".jpg"
                with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
                    tmp.write(file_data)
                    tmp_path = tmp.name

                try:
                    result = parse_photo(tmp_path)
                    self._json(result)
                finally:
                    Path(tmp_path).unlink(missing_ok=True)
                return

        self._json({"error": "No file uploaded"}, 400)

    def _handle_generate(self, params):
        text = params.get("text", [""])[0]
        if not text:
            self._json({"error": "text is required"}, 400)
            return

        kwargs = {}
        for key in ["price", "city", "contacts", "category", "description"]:
            val = params.get(key, [""])[0]
            if val:
                kwargs[key] = val

        # Handle photo_data from frontend
        photo_data_str = params.get("photo_data", [""])[0]
        if photo_data_str:
            try:
                kwargs["photo_data"] = json.loads(photo_data_str)
            except json.JSONDecodeError:
                pass

        # Handle ref_data from frontend
        ref_data_str = params.get("ref_data", [""])[0]
        if ref_data_str:
            try:
                kwargs["ref_data"] = json.loads(ref_data_str)
            except json.JSONDecodeError:
                pass

        try:
            result = generate(text, **kwargs)
            self._json(result)
        except Exception as e:
            self._json({"error": str(e)}, 500)

    def _handle_images(self, params):
        mode = params.get("mode", ["search"])[0]
        query = params.get("query", [""])[0]
        count = int(params.get("count", ["5"])[0])

        if not query:
            self._json({"error": "query is required"}, 400)
            return

        try:
            if mode == "ai":
                # Generate single image via Pollinations
                out_dir = IMAGES_DIR / "web"
                out_dir.mkdir(parents=True, exist_ok=True)
                output = out_dir / f"web_{hash(query) % 10000}.png"
                success = generate_image(query, output)
                urls = [f"/code/images/web/{output.name}"] if success else []
            else:
                # Search via Bing
                out_dir = IMAGES_DIR / "web"
                out_dir.mkdir(parents=True, exist_ok=True)
                success = search_and_download(query, out_dir, count=count)
                urls = [f"/code/images/web/{f.name}" for f in sorted(out_dir.glob("*.*"))][-count:]

            self._json({"urls": urls, "count": len(urls)})
        except Exception as e:
            self._json({"error": str(e)}, 500)

    def _json(self, data, status=200):
        body = json.dumps(data, ensure_ascii=False, indent=2).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", len(body))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format, *args):
        if "/api/" not in str(args[0]) if args else True:
            super().log_message(format, *args)


def main():
    import os
    port = int(os.environ.get("PORT", sys.argv[1] if len(sys.argv) > 1 else 8080))
    server = HTTPServer(("0.0.0.0", port), AvitoHandler)
    print(f"🚀 Avito-заполнятор запущен:")
    print(f"   http://localhost:{port}")
    print(f"   http://0.0.0.0:{port}")
    print(f"   Нажми Ctrl+C для остановки")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n👋 Остановлен")
        server.server_close()


if __name__ == "__main__":
    main()
