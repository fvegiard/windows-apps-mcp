# windows_apps_mcp — Connector for Windows desktop apps

An MCP server that lets Claude control native Windows apps (Microsoft Designer, etc.) via Windows UI Automation. Designer has no public API, so this works through its accessibility tree: list windows, inspect controls, click, type, send shortcuts, and take screenshots.

## Tools

| Tool | What it does |
|---|---|
| `windows_list_apps` | List open windows (titles + PIDs) |
| `windows_launch_app` | Launch an app by exe path or URI (`ms-designer:`) |
| `windows_focus_window` | Bring a window to the front |
| `windows_get_ui_tree` | Dump a window's UI element tree |
| `windows_find_elements` | Find buttons/fields by name, type, or AutomationId |
| `windows_click_element` | Click (or double-click) an element |
| `windows_type_text` | Type text, optionally into a specific field |
| `windows_send_keys` | Send shortcuts (`^s` = Ctrl+S, etc.) |
| `windows_screenshot` | Screenshot a window (returned as image) |
| `windows_get_element_text` | Read text/values from elements |

## Install (on your Windows machine)

```powershell
pip install mcp pywinauto
```

Test it runs:

```powershell
python windows_apps_mcp.py
```

(It will wait for stdio input — Ctrl+C to exit. No error = good.)

## Register in Claude Desktop

Add to `%APPDATA%\Claude\claude_desktop_config.json` (Settings → Developer → Edit Config):

```json
{
  "mcpServers": {
    "windows-apps": {
      "command": "python",
      "args": ["C:\\path\\to\\windows_apps_mcp.py"]
    }
  }
}
```

Replace the path with where you saved the file, then restart Claude Desktop.

## Example: Microsoft Designer

1. `windows_launch_app` with `target: "ms-designer:"` (or have Designer open)
2. `windows_list_apps` → find the Designer window title
3. `windows_get_ui_tree` with `window_title: ".*Designer.*"` to see available controls
4. `windows_click_element` with `name: "Save"`, `control_type: "Button"`
5. `windows_screenshot` to verify

## Notes

- Requires the apps to be running in your session (not locked screen).
- `click_input`/`type_keys` move the real mouse/keyboard — don't use the PC while it's working.
- Some Designer surfaces are web-rendered (Edge WebView2); they still expose UIA elements, but names may be less stable. Use `windows_get_ui_tree` to discover what's exposed.
- Test interactively with: `npx @modelcontextprotocol/inspector python windows_apps_mcp.py`
