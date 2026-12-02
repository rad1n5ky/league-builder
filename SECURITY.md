# Security

## Reporting a problem

Please report security problems privately through this repository's **Security → Report a vulnerability**
page, not in a public issue. You'll get a reply within a week.

## What the app does that matters for security

- It runs a small web server on your own PC (`127.0.0.1`, this computer only) and opens it in your browser.
  Requests from other websites are refused.
- It reads and writes files in the game folder and game save folder you choose in Settings, and keeps its
  settings, backups and stock copies in `%APPDATA%\ShowFranchiseManager`. It doesn't touch anything else.
- It never connects to the internet and uses no third-party Python packages.
- League files (`.showleague`) are plain JSON lists of changes. Loading one only ever runs the app's own edit
  steps on the game files; it can't run code.

## Supported versions

Only the latest release gets fixes.
