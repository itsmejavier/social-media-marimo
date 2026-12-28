from __future__ import annotations

import json
import socket
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import urlopen

EXPORT = Path(__file__).resolve().parent
MANIFEST_PATH = EXPORT / "manifest.json"


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *_args):
        pass


def load_manifest():
    return json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))


def manifest_urls(manifest):
    urls = []
    errors = []
    for chart in manifest.get("charts", []):
        name = chart.get("name", "<unnamed>")
        for condition in manifest.get("conditions", {}):
            for field in ("spec_files", "data_files", "meta_files", "fixture_files"):
                value = chart.get(field)
                if not isinstance(value, dict):
                    errors.append(f'{name}: missing manifest field "{field}"')
                    continue
                path = value.get(condition)
                if not path:
                    errors.append(f'{name}: missing manifest field "{field}.{condition}"')
                else:
                    urls.append((name, field, condition, path))
    for component in manifest.get("non_chart_components", []):
        name = component.get("name", "<unnamed component>")
        if "spec_files" in component:
            errors.append(f'{name}: non-chart component must not define spec_files')
        for condition in manifest.get("conditions", {}):
            for field in ("data_files", "meta_files", "fixture_files"):
                value = component.get(field)
                if not isinstance(value, dict):
                    errors.append(f'{name}: missing manifest field "{field}"')
                    continue
                path = value.get(condition)
                if not path:
                    errors.append(f'{name}: missing manifest field "{field}.{condition}"')
                else:
                    urls.append((name, field, condition, path))
    return urls, errors


def check_disk(manifest, urls):
    failures = []
    for chart, field, condition, relative in urls:
        target = EXPORT / relative
        if not target.is_file():
            failures.append(
                f'{chart} condition={condition or "n/a"} field={field}: '
                f"missing {relative}"
            )
    return failures


def run_http_checks(urls):
    handler = partial(QuietHandler, directory=str(EXPORT))
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    host, port = server.server_address
    failures = []
    successes = 0
    try:
        for chart, field, condition, relative in urls:
            url = f"http://{host}:{port}/{relative.replace(chr(92), '/') }"
            try:
                with urlopen(url, timeout=10) as response:
                    status = response.status
                    response.read(1)
                if status != 200:
                    failures.append(
                        f'{chart} condition={condition or "n/a"} field={field}: '
                        f"HTTP {status} URL={url}"
                    )
                else:
                    successes += 1
            except (HTTPError, URLError, TimeoutError, OSError) as exc:
                failures.append(
                    f'{chart} condition={condition or "n/a"} field={field}: '
                    f"{exc} URL={url}"
                )
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
    return successes, failures, port


def main():
    failures = []
    try:
        manifest = load_manifest()
    except Exception as exc:
        print(f"FAIL: cannot read manifest.json: {exc}")
        return 1
    urls, manifest_errors = manifest_urls(manifest)
    failures.extend(manifest_errors)
    disk_failures = check_disk(manifest, urls)
    failures.extend(disk_failures)
    successes, http_failures, port = run_http_checks(urls)
    failures.extend(http_failures)
    condition_count = len(manifest.get("conditions") or {})
    charts = len(manifest.get("charts", []))
    components = len(manifest.get("non_chart_components", []))
    expected = charts * 4 * condition_count + components * 3 * condition_count
    print(f"manifest charts={len(manifest.get('charts', []))}")
    print(f"manifest non-chart components={components}")
    print(f"expected URLs={expected}; tested URLs={len(urls)}")
    print(f"HTTP server=127.0.0.1:{port}")
    print(f"HTTP 200={successes}; failures={len(failures)}")
    if failures:
        print("FAILURES:")
        for failure in failures:
            print(f"- {failure}")
        return 1
    print("PASS: every spec/data/meta/fixture URL exists and returned HTTP 200")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
