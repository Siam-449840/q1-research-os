"""The researcher's own key: every human-only decision is signed with a passphrase that no program knows. [C53, C82]

Terminal and process checks (`approval_refusal`) can be walked around by a program running under the same user account:
it can open a pseudo-terminal, leave its process tree, or write the ledgers directly. A signature cannot be produced
without the passphrase, which is typed straight into `ssh-keygen` (this code never sees it) and is stored nowhere.

What this does not stop, and no check inside one user account can: a program that replaces this code, records the
keyboard, or makes a new key and signs again with it. The last one shows: the fingerprint changes and the owner's
passphrase stops working. A separate OS account for the AI, or a hardware key, closes the rest.
"""

from __future__ import annotations

import functools
import os
import subprocess
import tempfile
from pathlib import Path
from typing import Dict, List, Mapping, Optional, Tuple

import rosconfig

NAMESPACE = "q1-research-os"
ADOPT = "adopt-decisions"
SIGNED_EVENTS = {"approve", "approve-proposal", "checklist-remove", "retain-run", "rehash-data", "relock-tests",
                 "ack-injection", "hermes-pin", ADOPT}
PASSPHRASE_SECONDS = 180  # the manifest is locked while the owner types: never hold it for ever


def key_path(env: Optional[Mapping[str, str]] = None) -> Path:
    return rosconfig.config_path(env).parent / "owner_key"


def _ssh_keygen(*args: str, **kwargs) -> subprocess.CompletedProcess:
    # no ssh-agent: a key loaded there would sign for any program without asking for the passphrase
    env = {k: v for k, v in os.environ.items() if k not in {"SSH_AUTH_SOCK", "SSH_ASKPASS", "SSH_ASKPASS_REQUIRE"}}
    try:
        return subprocess.run(["ssh-keygen", *args], env=env, **kwargs)
    except FileNotFoundError:
        raise SystemExit("error: `ssh-keygen` is missing. It is part of OpenSSH (built into macOS and Windows 10+; on "
                         "Linux install `openssh-client`). Your decisions are signed with it. Nothing was recorded.")


def public_key(env: Optional[Mapping[str, str]] = None) -> str:
    """'ssh-ed25519 AAAA...' of the owner key on this computer, '' when there is none."""
    path = key_path(env).with_suffix(".pub")
    return " ".join(path.read_text(encoding="utf-8").split()[:2]) if path.is_file() else ""


def fingerprint(public: str) -> str:
    out = _ssh_keygen("-lf", "-", input=public + "\n", capture_output=True, text=True).stdout.split()
    return out[1] if len(out) > 1 else "unknown"


def has_passphrase(path: Path) -> bool:
    return _ssh_keygen("-y", "-P", "", "-f", str(path), capture_output=True, stdin=subprocess.DEVNULL).returncode != 0


def create_key() -> bool:
    """Make the owner key once. ssh-keygen itself asks for the passphrase, twice."""
    path = key_path()
    if path.exists() or public_key():
        print(f"You already have an owner key ({fingerprint(public_key())}). It is never replaced automatically.")
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    print("First time only: choose a passphrase (four or more random words). Every decision of yours is signed with it.\n"
          "Nobody can recover it and no program stores it. Never type it into a chat or give it to an AI.")
    code = _ssh_keygen("-q", "-t", "ed25519", "-a", "100", "-C", "research-owner", "-f", str(path)).returncode
    if code == 0 and not has_passphrase(path):
        path.unlink()
        path.with_suffix(".pub").unlink()
        print("No key was made: the passphrase was empty, so any program could have signed for you. Try again.")
        return False
    if code != 0:
        print("No key was made.")
        return False
    print(f"Your owner key: {fingerprint(public_key())}. Write this down; it must never change.")
    return True


def sign(message: str) -> str:
    """The owner's signature of `message`. Ends the command, with nothing recorded, when the passphrase is not given."""
    if not public_key():
        raise SystemExit("error: this is the researcher's own decision and needs the researcher's signature. The "
                         "researcher runs `rosctl owner-key setup` in a real terminal first. Nothing was recorded.")
    print(f"Sign with your passphrase (owner key {fingerprint(public_key())}):", flush=True)
    with tempfile.TemporaryDirectory() as tmp:
        doc = Path(tmp) / "decision"
        doc.write_text(message, encoding="utf-8")
        try:
            _ssh_keygen("-q", "-Y", "sign", "-f", str(key_path()), "-n", NAMESPACE, str(doc),
                        timeout=PASSPHRASE_SECONDS)
        except subprocess.TimeoutExpired:
            pass
        out = doc.with_name("decision.sig")
        signature = out.read_text(encoding="utf-8") if out.is_file() else ""
    if not signature or not verify(public_key(), message, signature):
        raise SystemExit("REFUSED: not signed (wrong or missing passphrase). Nothing was recorded.\n"
                         "AI agents: STOP here; only the researcher can sign.")
    return signature


@functools.lru_cache(maxsize=4096)
def verify(public: str, message: str, signature: str) -> bool:
    with tempfile.TemporaryDirectory() as tmp:
        allowed, sig = Path(tmp) / "allowed", Path(tmp) / "sig"
        allowed.write_text(f"owner {public}\n", encoding="utf-8")
        sig.write_text(signature, encoding="utf-8")
        return _ssh_keygen("-Y", "verify", "-f", str(allowed), "-I", "owner", "-n", NAMESPACE, "-s", str(sig),
                           input=message.encode("utf-8"), capture_output=True).returncode == 0


def needs_signature(entry: dict, earlier: List[dict]) -> bool:
    """Is this manifest entry a decision only the researcher may take?"""
    event = entry.get("event")
    if event == "track":  # `rosctl init` records the first choice; every later switch is the owner's
        return bool(earlier)
    if event == "writing-profile":  # free until the proposal is approved for the first time
        return any(e.get("event") == "approve-proposal" for e in earlier)
    return event in SIGNED_EVENTS


def trusted_key(entries: List[dict]) -> str:
    return public_key() or next((e["signer"] for e in reversed(entries) if e.get("sig") and e.get("signer")), "")


def signed_by_owner(entry: dict, entries: List[dict]) -> bool:
    trusted = trusted_key(entries)
    return bool(entry.get("sig")) and entry.get("signer") == trusted and verify(trusted, entry["hash"], entry["sig"])


def unsigned_decisions(entries: List[dict]) -> Tuple[List[dict], str]:
    """(human decisions without a valid signature, the key they were checked against). On the owner's computer that is
    the owner's key; elsewhere (a reviewer, CI) it is the key named in the last signed entry."""
    trusted = trusted_key(entries)
    signed = [e for e in entries if signed_by_owner(e, entries)]
    good = {e["hash"] for e in signed}
    for e in signed:
        if e.get("event") == ADOPT:
            good.update(e.get("covers", []))
    return [e for n, e in enumerate(entries) if needs_signature(e, entries[:n]) and e["hash"] not in good], trusted


def describe(entries: List[dict]) -> str:
    shown = ", ".join(f"line {e['seq']} {e.get('event')} {e.get('stage')}" for e in entries[:6])
    return shown + (f" and {len(entries) - 6} more" if len(entries) > 6 else "")
