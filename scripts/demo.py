"""Exercise an installed service over owned loopback HTTP using synthetic data."""

import argparse
import json
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path


def demonstrate(python: Path, output: Path) -> None:
    root = Path(__file__).resolve().parents[1]
    qa = root / ".qa"
    qa.mkdir(exist_ok=True)
    lines = [
        "PROJECT 015 — ACTUAL INSTALLED SYNTHETIC HTTP DEMONSTRATION",
        "Loopback only. UTC timestamps are actual observations, not benchmarks.",
        "",
    ]
    with tempfile.TemporaryDirectory(prefix="smoke-", dir=qa) as temporary:
        database = Path(temporary) / "inventory.sqlite3"
        subprocess.run(
            [
                str(python),
                "-I",
                "-m",
                "inventory_api",
                "init-db",
                "--database",
                str(database),
            ],
            cwd=root.parent,
            check=True,
            capture_output=True,
        )
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            port = probe.getsockname()[1]
        process = subprocess.Popen(
            [
                str(python),
                "-I",
                "-m",
                "inventory_api",
                "serve",
                "--database",
                str(database),
                "--port",
                str(port),
            ],
            cwd=root.parent,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
        )
        base = f"http://127.0.0.1:{port}"
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

        def request(method, path, expected, payload=None, record=True):
            data = json.dumps(payload).encode() if payload is not None else None
            req = urllib.request.Request(
                base + path,
                data=data,
                method=method,
                headers={"Content-Type": "application/json"},
            )
            try:
                response = opener.open(req, timeout=2)
            except urllib.error.HTTPError as error:
                response = error
            with response:
                status, body = response.status, response.read(65536)
            assert status == expected, (method, path, status)
            result = json.loads(body) if body else None
            if record:
                lines.extend(
                    [
                        f"{method} {path}"
                        + (" " + json.dumps(payload) if payload is not None else ""),
                        f"HTTP {status}",
                        json.dumps(result, ensure_ascii=False, sort_keys=True)
                        if result is not None
                        else "(empty body)",
                        "",
                    ]
                )
            return result

        try:
            deadline = time.monotonic() + 10
            while True:
                if process.poll() is not None:
                    raise RuntimeError("Synthetic server exited before readiness.")
                try:
                    request("GET", "/health", 200, record=False)
                    break
                except (urllib.error.URLError, TimeoutError):
                    if time.monotonic() >= deadline:
                        raise RuntimeError(
                            "Synthetic server did not become ready."
                        ) from None
                    time.sleep(0.03)
            assert request("GET", "/health", 200) == {"status": "ok"}
            product = request(
                "POST",
                "/products",
                201,
                {"sku": " demo-01 ", "name": "Demo item", "quantity": 2},
            )
            ident = product["id"]
            assert product["sku"] == "DEMO-01" and product["quantity"] == 2
            history = request("GET", f"/products/{ident}/movements", 200)
            assert history["total"] == 1 and history["items"][0]["adjustment"] == 2
            added = request(
                "POST",
                f"/products/{ident}/movements",
                201,
                {"adjustment": 3, "reason": "Synthetic restock"},
            )
            assert added["resulting_quantity"] == 5
            removed = request(
                "POST",
                f"/products/{ident}/movements",
                201,
                {"adjustment": -2, "reason": "Synthetic allocation"},
            )
            assert removed["resulting_quantity"] == 3
            request(
                "POST",
                f"/products/{ident}/movements",
                409,
                {"adjustment": -4, "reason": "Insufficient stock example"},
            )
            assert request("GET", f"/products/{ident}", 200)["quantity"] == 3
            assert (
                request(
                    "PATCH", f"/products/{ident}", 200, {"name": "Demo item revised"}
                )["quantity"]
                == 3
            )
            request("PATCH", f"/products/{ident}", 422, {"quantity": 100})
            request("POST", "/products", 409, {"sku": "demo-01", "name": "Duplicate"})
            request(
                "POST",
                f"/products/{ident}/movements",
                422,
                {"adjustment": 0, "reason": "No change"},
            )
            history = request(
                "GET",
                f"/products/{ident}/movements?limit=2&offset=1",
                200,
                record=False,
            )
            assert history["total"] == 3 and [
                row["adjustment"] for row in history["items"]
            ] == [3, -2]
            empty = request(
                "POST",
                "/products",
                201,
                {"sku": "DEMO-02", "name": "Empty demo item"},
                record=False,
            )
            assert (
                request("GET", f"/products/{empty['id']}/movements", 200, record=False)[
                    "total"
                ]
                == 0
            )
            assert request("GET", "/products?limit=1", 200, record=False)["total"] == 2
            request("GET", "/products/99999", 404)
            request("GET", "/openapi.json", 200, record=False)
        finally:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)
            if process.stderr:
                process.stderr.close()
    output.parent.mkdir(exist_ok=True)
    output.write_text("\n".join(lines), encoding="utf-8")
    print(
        "PASS: installed loopback stock changes, immutable history, insufficient-stock "
        "rejection, metadata editing, pagination and validation"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--python", type=Path, default=Path(sys.executable))
    parser.add_argument("--output", type=Path, default=Path(".qa/demo.txt"))
    args = parser.parse_args()
    demonstrate(args.python.absolute(), args.output.absolute())
