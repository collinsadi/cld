#!/usr/bin/env python3
"""
cld - Claude Code profile switcher
Backs up and switches between multiple Claude Code auth profiles.

Usage:
  cld auth backup <alias>       Save current credentials as a named profile
  cld auth switch <alias>       Switch to a saved profile
  cld auth list                 List all saved profiles
  cld auth delete <alias>       Delete a saved profile
  cld auth current              Show which profile is active (if known)
  cld auth whoami               Run `claude /status` to check active session
"""

import argparse
import json
import os
import platform
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

# ─── Paths ────────────────────────────────────────────────────────────────────

SYSTEM = platform.system()  # 'Darwin', 'Linux', 'Windows'

def claude_config_dir() -> Path:
    r"""~/.claude or %USERPROFILE%\.claude"""
    base = os.environ.get("CLAUDE_CONFIG_DIR")
    if base:
        return Path(base)
    return Path.home() / ".claude"

def credentials_path() -> Path:
    return claude_config_dir() / ".credentials.json"

def profiles_dir() -> Path:
    """Where we store our profile backups: ~/.claude-profiles/"""
    d = Path.home() / ".claude-profiles"
    d.mkdir(mode=0o700, exist_ok=True)
    return d

def profile_path(alias: str) -> Path:
    return profiles_dir() / f"{alias}.json"

def meta_path() -> Path:
    """Stores metadata like which profile is currently active."""
    return profiles_dir() / "_meta.json"

# ─── macOS Keychain helpers ────────────────────────────────────────────────────

# Claude Code renamed its Keychain service; try current name first, then legacy.
KEYCHAIN_SERVICES = ("Claude Code-credentials", "claude-code")

def keychain_export() -> tuple[dict | None, str | None]:
    """Read Claude Code credentials from macOS Keychain. Returns (data, service) or (None, None)."""
    for service in KEYCHAIN_SERVICES:
        try:
            result = subprocess.run(
                ["security", "find-generic-password", "-s", service, "-w"],
                capture_output=True, text=True
            )
            if result.returncode != 0:
                continue
            raw = result.stdout.strip()
            if raw:
                return json.loads(raw), service
        except Exception as e:
            print(f"[warn] Could not read keychain ({service}): {e}", file=sys.stderr)
    return None, None

def keychain_import(data: dict, service: str | None = None) -> bool:
    """Write credentials back to macOS Keychain."""
    target = service or KEYCHAIN_SERVICES[0]
    try:
        raw = json.dumps(data)
        for name in KEYCHAIN_SERVICES:
            subprocess.run(
                ["security", "delete-generic-password", "-s", name],
                capture_output=True
            )
        result = subprocess.run(
            [
                "security", "add-generic-password",
                "-s", target,
                "-a", os.environ.get("USER", "claude"),
                "-w", raw,
            ],
            capture_output=True, text=True
        )
        return result.returncode == 0
    except Exception as e:
        print(f"[error] Could not write keychain: {e}", file=sys.stderr)
        return False

# ─── Cross-platform credential read/write ─────────────────────────────────────

def read_credentials() -> dict | None:
    """Read current Claude Code credentials from the platform-appropriate store."""
    if SYSTEM == "Darwin":
        creds, _ = keychain_export()
        if creds:
            return creds
        # Fall back to file if keychain entry is absent
    cred_file = credentials_path()
    if cred_file.exists():
        try:
            return json.loads(cred_file.read_text())
        except Exception as e:
            print(f"[error] Could not read {cred_file}: {e}", file=sys.stderr)
    return None

def write_credentials(data: dict) -> bool:
    """Write credentials to the platform-appropriate store."""
    if SYSTEM == "Darwin":
        _, service = keychain_export()
        ok = keychain_import(data, service)
        if not ok:
            print("[warn] Keychain write failed; falling back to file.", file=sys.stderr)
        else:
            return True
    # Linux / Windows (or macOS fallback)
    cred_file = credentials_path()
    cred_file.parent.mkdir(mode=0o700, exist_ok=True)
    try:
        cred_file.write_text(json.dumps(data, indent=2))
        cred_file.chmod(0o600)
        return True
    except Exception as e:
        print(f"[error] Could not write {cred_file}: {e}", file=sys.stderr)
        return False

# ─── Meta helpers ──────────────────────────────────────────────────────────────

def read_meta() -> dict:
    mp = meta_path()
    if mp.exists():
        try:
            return json.loads(mp.read_text())
        except Exception:
            pass
    return {}

def write_meta(data: dict):
    meta_path().write_text(json.dumps(data, indent=2))

# ─── Commands ──────────────────────────────────────────────────────────────────

def cmd_backup(alias: str):
    """Save current credentials under <alias>."""
    creds = read_credentials()
    if not creds:
        print("[error] No active Claude Code credentials found. Are you logged in?")
        print("        Run `claude` and log in first, then back up.")
        sys.exit(1)

    dest = profile_path(alias)
    if dest.exists():
        answer = input(f"Profile '{alias}' already exists. Overwrite? [y/N] ").strip().lower()
        if answer != "y":
            print("Aborted.")
            sys.exit(0)

    dest.write_text(json.dumps(creds, indent=2))
    dest.chmod(0o600)

    meta = read_meta()
    meta.setdefault("profiles", {})[alias] = {
        "saved_at": datetime.now().isoformat(timespec="seconds"),
    }
    write_meta(meta)

    print(f"✓ Backed up current credentials as profile '{alias}'")
    print(f"  Stored at: {dest}")


def cmd_switch(alias: str):
    """Switch to the saved <alias> profile."""
    src = profile_path(alias)
    if not src.exists():
        print(f"[error] No profile named '{alias}' found.")
        print("        Use `cld auth list` to see available profiles.")
        sys.exit(1)

    try:
        creds = json.loads(src.read_text())
    except Exception as e:
        print(f"[error] Could not read profile file: {e}")
        sys.exit(1)

    # Backup current credentials before switching (safety net)
    current = read_credentials()
    if current:
        safety = profiles_dir() / "_previous.json"
        safety.write_text(json.dumps(current, indent=2))
        safety.chmod(0o600)

    if not write_credentials(creds):
        print("[error] Failed to write credentials. Switch aborted.")
        sys.exit(1)

    meta = read_meta()
    meta["active"] = alias
    meta["switched_at"] = datetime.now().isoformat(timespec="seconds")
    write_meta(meta)

    print(f"✓ Switched to profile '{alias}'")
    print("  Run `claude /status` inside Claude Code to verify.")


def cmd_list():
    """List all saved profiles."""
    meta = read_meta()
    profiles_info = meta.get("profiles", {})
    active = meta.get("active")

    pdir = profiles_dir()
    files = sorted(p.stem for p in pdir.glob("*.json") if not p.stem.startswith("_"))

    if not files:
        print("No profiles saved yet.")
        print("  Log in with `claude`, then run: cld auth backup <alias>")
        return

    print(f"{'ALIAS':<20}  {'SAVED AT':<22}  {'STATUS'}")
    print("─" * 60)
    for alias in files:
        info = profiles_info.get(alias, {})
        saved = info.get("saved_at", "unknown")
        status = "← active" if alias == active else ""
        print(f"{alias:<20}  {saved:<22}  {status}")


def cmd_delete(alias: str):
    """Delete a saved profile."""
    dest = profile_path(alias)
    if not dest.exists():
        print(f"[error] No profile named '{alias}' found.")
        sys.exit(1)

    answer = input(f"Delete profile '{alias}'? [y/N] ").strip().lower()
    if answer != "y":
        print("Aborted.")
        sys.exit(0)

    dest.unlink()
    meta = read_meta()
    meta.get("profiles", {}).pop(alias, None)
    if meta.get("active") == alias:
        del meta["active"]
    write_meta(meta)
    print(f"✓ Deleted profile '{alias}'")


def cmd_current():
    """Show which profile is currently marked active."""
    meta = read_meta()
    active = meta.get("active")
    if active:
        switched = meta.get("switched_at", "unknown time")
        print(f"Active profile: {active}  (switched at {switched})")
    else:
        print("No profile is marked active (credentials may have been set manually).")


def cmd_whoami():
    """Convenience: run `claude /status` to confirm active session."""
    print("Running `claude /status` …\n")
    try:
        subprocess.run(["claude", "/status"], check=False)
    except FileNotFoundError:
        print("[error] `claude` command not found. Is Claude Code installed?")
        sys.exit(1)


# ─── Entry point ──────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        prog="cld",
        description="Claude Code profile switcher — backup and switch auth credentials",
    )
    sub = parser.add_subparsers(dest="group")

    auth = sub.add_parser("auth", help="Manage Claude Code auth profiles")
    auth_sub = auth.add_subparsers(dest="command")

    p_backup = auth_sub.add_parser("backup", help="Save current credentials as a profile")
    p_backup.add_argument("alias", help="Name for this profile (e.g. 'work', 'personal')")

    p_switch = auth_sub.add_parser("switch", help="Switch to a saved profile")
    p_switch.add_argument("alias", help="Profile alias to switch to")

    auth_sub.add_parser("list", help="List all saved profiles")

    p_delete = auth_sub.add_parser("delete", help="Delete a saved profile")
    p_delete.add_argument("alias", help="Profile alias to delete")

    auth_sub.add_parser("current", help="Show the currently active profile")
    auth_sub.add_parser("whoami", help="Run `claude /status` to confirm active session")

    args = parser.parse_args()

    if args.group != "auth" or not args.command:
        parser.print_help()
        sys.exit(0)

    dispatch = {
        "backup":  lambda: cmd_backup(args.alias),
        "switch":  lambda: cmd_switch(args.alias),
        "list":    cmd_list,
        "delete":  lambda: cmd_delete(args.alias),
        "current": cmd_current,
        "whoami":  cmd_whoami,
    }
    dispatch[args.command]()


if __name__ == "__main__":
    main()