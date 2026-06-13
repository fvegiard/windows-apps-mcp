# NOTES.md — windows-apps-mcp

## Project Overview
An MCP server that lets Claude (or other MCP clients) control native Windows desktop apps (e.g. Microsoft Designer) via Windows UI Automation. Since many apps (like Designer) have no public API, this uses pywinauto's UIA backend to inspect accessibility tree, find elements, click, type, send shortcuts, capture screenshots, etc.

## Files
- `windows_apps_mcp.py` — Main MCP server (FastMCP + pywinauto). Defines 10 tools.
- `README.md` — Installation, registration in Claude Desktop, tool list, usage example for Designer.
- `.gitignore` — Standard Python + venv ignores.
- `NOTES.md` — This file (project notes, status, history).

## Tools Implemented
| Tool                    | Description |
|-------------------------|-------------|
| windows_list_apps      | List open windows (title, pid, class) |
| windows_launch_app     | Launch by exe/URI (e.g. "ms-designer:") |
| windows_focus_window   | Bring window forward |
| windows_get_ui_tree    | Dump nested UI element tree (names, types, rects, auto-ids) |
| windows_find_elements  | Search descendants by name/control_type/auto_id |
| windows_click_element  | Click (or double) an element by match + index |
| windows_type_text      | Type text (optionally focus element first, clear_first) |
| windows_send_keys      | Send pywinauto key sequences (e.g. ^s for Ctrl+S) |
| windows_screenshot     | Capture window as PNG image (MCP Image type) |
| windows_get_element_text | Read value/text from elements |

## Status (as of 2026-06-13)
- ✅ Core functionality working (per README and code review)
- ✅ Version controlled (git init + initial commit)
- ✅ Basic documentation (README + NOTES)
- ⚠️ No requirements.txt yet (deps: mcp, pywinauto, pydantic)
- ⚠️ No tests / examples beyond doc
- ⚠️ __pycache__ and .venv present locally (ignored in git)
- ⚠️ Runs only on Windows (uses pywinauto UIA)
- ⚠️ Input is real (mouse/keyboard) — do not use PC during automation

## Installation & Usage
See README.md. Requires:
```powershell
pip install mcp pywinauto
python windows_apps_mcp.py
```
Register in `%APPDATA%\Claude\claude_desktop_config.json`.

Test with `@modelcontextprotocol/inspector`.

## TODO / Future
- Add `requirements.txt` and `pyproject.toml` or setup.py for packaging
- Add unit/integration tests (mock pywinauto?)
- Support more apps; document stable selectors for common ones
- Handle WebView2 / Edge content better (names less stable)
- Add error handling / retries for transient UI states
- Consider MCP resources or prompts
- CI / linting (ruff, mypy?)
- Publish to PyPI? or keep as local script
- Integrate with open-cowork / COWORK workspace

## History
- Initial creation: ~2026-06-12 (file timestamps)
- Review & clean (this task): 2026-06-13
  - Checked git status: not a repo
  - `git init`
  - Added `.gitignore`
  - Added `NOTES.md`
  - Committed initial files (README, .gitignore, windows_apps_mcp.py, NOTES.md)
  - Attempted remote (see below)

## Remote / GitHub
- No pre-existing public repo matching "windows-apps-mcp" found.
- Local git initialized.
- Push attempted via MCP GitHub tools (if authenticated).

## Notes from COWORK
- Part of `mcp-servers/` workspace.
- Follows workspace rules (one project per folder, etc.).
- Only GitHub-sourced installs (this uses standard mcp + pywinauto from PyPI, which are established).

## Quick Commands
```bash
git status
git log --oneline
python windows_apps_mcp.py
```
