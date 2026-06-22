# cld — Claude Code Profile Switcher

Quickly back up and switch between multiple Claude Code accounts.

## Install

```bash
bash install.sh
```

This copies `cld` to `~/.local/bin/`. If that directory isn't on your PATH, the installer will tell you what to add to your shell profile.

## Workflow

### 1. Log in and back up your first account

```bash
# In your terminal, log in normally:
claude       # follow the browser auth flow

# Then back it up with an alias:
cld auth backup personal
```

### 2. Log out and add a second account

```bash
# Inside Claude Code, run:
#   /logout
# Or from the shell:
claude logout

# Log in as the new account:
claude       # browser auth for account #2

cld auth backup work
```

### 3. Switch between profiles

```bash
cld auth switch personal   # swap in personal account credentials
cld auth switch work       # swap in work account credentials
```

After switching, the next `claude` session will use the swapped-in credentials. You don't need to log in again.

### Other commands

```bash
cld auth list              # show all profiles and which is active
cld auth current           # show which profile was last activated
cld auth whoami            # runs `claude /status` to confirm live session
cld auth delete work       # remove a saved profile
```

## How it works

| Platform | Where credentials live                          |
|----------|-------------------------------------------------|
| macOS    | System Keychain (`Claude Code-credentials` entry) |
| Linux    | `~/.claude/.credentials.json` (mode 0600)       |
| Windows  | `%USERPROFILE%\.claude\.credentials.json`       |

`cld` reads from and writes to the same location Claude Code uses. Profiles are saved in `~/.claude-profiles/<alias>.json` (mode 0600). Before every switch, the previous credentials are automatically saved to `~/.claude-profiles/_previous.json` as a safety net.

## Security notes

- Profile files inherit 0600 permissions — readable only by you.
- Never commit `~/.claude-profiles/` to version control.
- On macOS the source of truth is the Keychain; the profile files are just portable backups.
- After switching profiles, run `claude /status` (or `cld auth whoami`) to confirm the right account is active.