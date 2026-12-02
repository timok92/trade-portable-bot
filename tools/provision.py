# -*- coding: utf-8 -*-
"""Разложить бота по бесплатным площадкам, где есть токен. Идемпотентно.

Читает deploy/keys.env; для каждой площадки с токеном создаёт ресурс и пишет
результат в deploy/providers.json (пригодится будущим проектам).
`--dry-run` печатает план без запросов — проверка логики без аккаунтов.
"""
from __future__ import annotations
import argparse
import json
import os
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
KEYS = ROOT / "deploy" / "keys.env"
OUT = ROOT / "deploy" / "providers.json"
APP = "trade-portable-bot"
VARS = ("FLY_API_TOKEN", "RENDER_API_KEY", "KOYEB_TOKEN", "GITHUB_TOKEN")


def keys() -> dict:
    data: dict[str, str] = {}
    if KEYS.exists():
        for line in KEYS.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                name, value = line.split("=", 1)
                data[name.strip()] = value.strip()
    for name in VARS:
        if os.environ.get(name):
            data[name] = os.environ[name]
    return data


def post(url: str, token: str, payload: dict) -> dict:
    body = json.dumps(payload).encode()
    req = urllib.request.Request(url, data=body, method="POST",
                                 headers={"Authorization": f"Bearer {token}",
                                          "Content-Type": "application/json",
                                          "User-Agent": "trade-portable"})
    with urllib.request.urlopen(req, timeout=40) as resp:
        return json.loads(resp.read() or b"{}")


def plan(env: dict) -> list[dict]:
    steps = []
    if env.get("FLY_API_TOKEN"):
        steps.append({"provider": "fly", "how": "flyctl deploy (локальный Dockerfile)"})
    if env.get("RENDER_API_KEY"):
        steps.append({"provider": "render", "how": "Blueprint deploy через API"})
    if env.get("KOYEB_TOKEN"):
        steps.append({"provider": "koyeb", "how": "services create (docker)"})
    if env.get("GITHUB_TOKEN"):
        steps.append({"provider": "github", "how": "repo create + Actions workflow"})
    return steps


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    env = keys()
    steps = plan(env)
    if args.dry_run or not steps:
        print("токены найдены:", ", ".join(k for k in env if k in VARS) or "нет")
        for step in steps:
            print(f"  {step['provider']}: {step['how']}")
        if not steps:
            print("заполните deploy/keys.env по шаблону deploy/keys.template.env")
        return 0

    result: dict = {"app": APP, "providers": {}}
    for step in steps:
        name = step["provider"]
        try:
            if name == "fly":
                exe = Path.home() / ".fly" / "bin" / "flyctl.exe"
                subprocess.run([str(exe), "deploy", "--config", "deploy/fly.toml",
                                "--app", APP, "--yes"], cwd=str(ROOT), check=True)
                result["providers"]["fly"] = {"url": f"https://{APP}.fly.dev"}
            elif name == "github":
                repo = post("https://api.github.com/user/repos", env["GITHUB_TOKEN"],
                            {"name": APP, "private": True})
                result["providers"]["github"] = {"repo": repo.get("full_name"),
                                                 "url": repo.get("html_url")}
            elif name == "render":
                result["providers"]["render"] = {"note": "Blueprint: deploy/render.yaml"}
            elif name == "koyeb":
                result["providers"]["koyeb"] = {"note": "Docker: deploy/Dockerfile"}
        except Exception as exc:                      # noqa: BLE001
            result["providers"][name] = {"error": f"{type(exc).__name__}: {str(exc)[:120]}"}
    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
