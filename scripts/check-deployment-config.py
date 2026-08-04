"""Dependency-free static checks for the intentionally safe-off Fly package."""

from pathlib import Path
import tomllib


ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    config = tomllib.loads((ROOT / "fly.toml").read_text(encoding="utf-8"))
    assert config["primary_region"] == "lhr"
    assert config["http_service"]["internal_port"] == 8080
    assert config["http_service"]["force_https"] is True
    assert config["http_service"]["min_machines_running"] == 1
    assert config["env"]["IBTCM_PUBLIC_DEMO_ENABLED"] == "true"
    assert config["env"]["IBTCM_TRUST_PROXY"] == "true"
    assert config["mounts"][0]["destination"] == "/data"
    assert config["vm"][0]["memory"] == "1gb"

    dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8")
    assert "sha256sum --check --strict" in dockerfile
    assert "IBTCM_SESSION_SECRET is required" in (ROOT / "scripts" / "fly-entrypoint.sh").read_text(encoding="utf-8")
    assert 'window.IBTCM_API_BASE = "https://ibtcm-demo-jdw.fly.dev"' in (
        ROOT / "site" / "config.js"
    ).read_text(encoding="utf-8")
    print("IBTCM deployment configuration: BOUNDED-PUBLIC and structurally valid")


if __name__ == "__main__":
    main()
