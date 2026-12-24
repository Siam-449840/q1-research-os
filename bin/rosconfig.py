"""Per-user settings that must never enter a project or the repository (emails, API keys, local paths).

Read order: environment variable, then ~/.config/q1-research-os/config.json ($XDG_CONFIG_HOME respected).
An unset key returns "" so callers skip that route and log why, instead of failing.
"""
from __future__ import annotations

import json
import os
import secrets
from pathlib import Path
from typing import Dict, Mapping, Optional

# key -> (environment variable, secret?, what it is for)
KEYS: Dict[str, tuple] = {
    "unpaywall_email": ("ROS_UNPAYWALL_EMAIL", True, "contact email the Unpaywall API requires"),
    "core_api_key": ("CORE_API_KEY", True, "free CORE API key (core.ac.uk)"),
    "openalex_api_key": ("OPENALEX_API_KEY", True, "optional free OpenAlex key: searches go on when anonymous ones are limited"),
    "s2_api_key": ("S2_API_KEY", True, "optional Semantic Scholar API key for higher search/snowball rate limits"),
    "zotero_data_dir": ("ROS_ZOTERO_DATA_DIR", False, "local Zotero data folder (holds zotero.sqlite and storage/)"),
    "dataverse_url": ("ROS_DATAVERSE_URL", False, "Dataverse installation `rosctl search-data` queries "
                                                  "(default https://dataverse.harvard.edu)"),
    "institution_proxy_prefix": ("ROS_INSTITUTION_PROXY", False, "optional institutional EZproxy/OpenAthens https:// prefix for legal paywalled access"),
    "auto_update": ("ROS_AUTO_UPDATE", False, "desktop app: 'off' stops installing new releases by itself on quit (default on)"),
}


def config_path(env: Optional[Mapping[str, str]] = None) -> Path:
    env = os.environ if env is None else env
    base = env.get("XDG_CONFIG_HOME") or str(Path(env.get("HOME") or Path.home()) / ".config")
    return Path(base) / "q1-research-os" / "config.json"


def load(env: Optional[Mapping[str, str]] = None) -> Dict[str, str]:
    path = config_path(env)
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"{path} is not valid JSON ({exc}); fix or delete it") from exc
    return {k: str(v) for k, v in data.items() if k in KEYS} if isinstance(data, dict) else {}


def get(key: str, env: Optional[Mapping[str, str]] = None) -> str:
    env = os.environ if env is None else env
    return (env.get(KEYS[key][0]) or load(env).get(key) or "").strip()


def validate(key: str, value: str) -> str:
    if key not in KEYS:
        raise ValueError(f"unknown key '{key}'; known: {', '.join(KEYS)}")
    value = value.strip()
    if key == "unpaywall_email" and ("@" not in value or " " in value):
        raise ValueError("unpaywall_email must be an email address")
    if key == "zotero_data_dir":
        value = str(Path(value).expanduser())
        if not (Path(value) / "zotero.sqlite").is_file():
            raise ValueError(f"{value} has no zotero.sqlite (Zotero: Settings > Advanced > Files and Folders > Data Directory)")
    if key == "auto_update":
        value = value.lower()
        if value not in {"on", "off"}:
            raise ValueError("auto_update is either on or off")
    if key == "dataverse_url" and not value.startswith("https://"):
        raise ValueError("dataverse_url must be an https:// address, e.g. https://dataverse.harvard.edu")
    if key == "institution_proxy_prefix":
        if not value.startswith("https://") or any(ch.isspace() for ch in value):
            raise ValueError("institution_proxy_prefix must be an https:// URL prefix without spaces, e.g. https://ezproxy.uni.edu/login?url=")
        import urllib.parse
        import rosaccess
        parts = urllib.parse.urlsplit(value)
        if not parts.hostname or parts.username or parts.password:
            raise ValueError("institution_proxy_prefix must have a valid hostname and no embedded credentials")
        if rosaccess.is_blocked(value):
            raise ValueError("institution_proxy_prefix cannot point to a blocked shadow-library host")
        for _, qv in urllib.parse.parse_qsl(parts.query, keep_blank_values=True):
            if rosaccess.is_blocked(qv):
                raise ValueError("institution_proxy_prefix query cannot reference a blocked shadow-library host")
    if not value:
        raise ValueError("empty value; use `rosctl config unset` to remove a key")
    return value


def save(values: Dict[str, str], env: Optional[Mapping[str, str]] = None) -> Path:
    """Write atomically, readable by the user only (it may hold keys)."""
    path = config_path(env)
    path.parent.mkdir(parents=True, exist_ok=True)
    os.chmod(path.parent, 0o700)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.{secrets.token_hex(4)}.tmp")  # unique per writer
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(values, fh, indent=2, sort_keys=True)
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)  # a full disk must not leave a copy of the keys behind
    return path


def shown(key: str, value: str) -> str:
    if not value:
        return "(not set)"
    return value[:2] + "***" if KEYS[key][1] else value
