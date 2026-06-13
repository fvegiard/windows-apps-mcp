#!/usr/bin/env python3
"""MCP server for controlling Windows desktop apps (e.g., Microsoft Designer) via UI Automation.

Uses pywinauto's UIA backend. Apps without a public API (like Microsoft
Designer) are controlled through their accessibility tree: find windows,
inspect controls, click, type, and capture screenshots.

Run with stdio transport (default) and register in Claude Desktop config.
"""

import io
import json
import subprocess
from typing import Optional

from pydantic import BaseModel, Field, ConfigDict
from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.utilities.types import Image

try:
    from pywinauto import Desktop
except ImportError as e:  # pragma: no cover
    raise SystemExit(
        "pywinauto is required. Install with: pip install pywinauto"
    ) from e

mcp = FastMCP("windows_apps_mcp")

MAX_TREE_DEPTH = 6
MAX_CHILDREN_PER_NODE = 40


# ---------- helpers ----------

def _desktop() -> Desktop:
    return Desktop(backend="uia")


def _get_window(title_re: str):
    """Find a top-level window by regex title match."""
    try:
        win = _desktop().window(title_re=title_re)
        win.wait("exists", timeout=5)
        return win
    except Exception as e:
        raise RuntimeError(
            f"No window matching title pattern '{title_re}'. "
            f"Use windows_list_apps to see open windows. ({type(e).__name__})"
        )


def _element_info(el) -> dict:
    """Compact JSON-safe description of a UIA element."""
    try:
        rect = el.rectangle()
        rect_d = {"left": rect.left, "top": rect.top, "right": rect.right, "bottom": rect.bottom}
    except Exception:
        rect_d = None
    return {
        "name": el.window_text()[:120],
        "control_type": getattr(el.element_info, "control_type", None),
        "auto_id": getattr(el.element_info, "automation_id", "") or None,
        "class_name": getattr(el.element_info, "class_name", "") or None,
        "enabled": bool(el.is_enabled()) if hasattr(el, "is_enabled") else None,
        "visible": bool(el.is_visible()) if hasattr(el, "is_visible") else None,
        "rect": rect_d,
    }


def _walk_tree(el, depth: int, max_depth: int) -> dict:
    node = _element_info(el)
    if depth < max_depth:
        children = []
        try:
            for child in el.children()[:MAX_CHILDREN_PER_NODE]:
                children.append(_walk_tree(child, depth + 1, max_depth))
        except Exception:
            pass
        if children:
            node["children"] = children
    return node


def _find_descendants(win, name: Optional[str], control_type: Optional[str],
                      auto_id: Optional[str], limit: int) -> list:
    kwargs = {}
    if name:
        kwargs["title_re"] = name
    if control_type:
        kwargs["control_type"] = control_type
    if auto_id:
        kwargs["auto_id"] = auto_id
    try:
        return win.descendants(**kwargs)[:limit]
    except Exception:
        return []


def _err(e: Exception) -> str:
    return f"Error: {type(e).__name__}: {e}"


# ---------- input models ----------

class WindowInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    window_title: str = Field(..., description="Regex matched against window titles, e.g. 'Designer.*' or '.*\\.webp.*'", min_length=1)


class LaunchInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    target: str = Field(..., description="Executable path, app name on PATH, or URI (e.g. 'ms-designer:', 'notepad.exe', 'C:/Program Files/app.exe')", min_length=1)


class FindInput(WindowInput):
    name: Optional[str] = Field(default=None, description="Regex matched against element names/labels")
    control_type: Optional[str] = Field(default=None, description="UIA control type, e.g. 'Button', 'Edit', 'MenuItem', 'TabItem', 'Text'")
    auto_id: Optional[str] = Field(default=None, description="Exact AutomationId")
    limit: int = Field(default=25, ge=1, le=100, description="Max elements to return")


class TreeInput(WindowInput):
    max_depth: int = Field(default=4, ge=1, le=MAX_TREE_DEPTH, description="Tree depth to walk (keep small; trees are large)")


class ClickInput(FindInput):
    index: int = Field(default=0, ge=0, description="Which match to click if several match (0-based)")
    double: bool = Field(default=False, description="Double-click instead of single click")


class TypeInput(WindowInput):
    text: str = Field(..., description="Text to type into the focused control")
    name: Optional[str] = Field(default=None, description="Optional element name regex to click/focus first")
    control_type: Optional[str] = Field(default=None, description="Optional control type filter for the target element")
    clear_first: bool = Field(default=False, description="Select-all + delete before typing")


class KeysInput(WindowInput):
    keys: str = Field(..., description="pywinauto key string, e.g. '^s' (Ctrl+S), '%{F4}' (Alt+F4), '{ENTER}', '^+z'")


# ---------- tools ----------

@mcp.tool(
    name="windows_list_apps",
    annotations={"title": "List Open Windows", "readOnlyHint": True, "destructiveHint": False,
                 "idempotentHint": True, "openWorldHint": False},
)
async def windows_list_apps() -> str:
    """List all visible top-level windows with their titles and process IDs.

    Returns: JSON list of {title, pid, class_name}. Use a title from this list
    (as a regex) for the window_title parameter of other tools.
    """
    try:
        out = []
        for w in _desktop().windows():
            title = w.window_text()
            if title.strip():
                out.append({
                    "title": title,
                    "pid": w.process_id(),
                    "class_name": w.element_info.class_name,
                })
        return json.dumps(out, indent=1)
    except Exception as e:
        return _err(e)


@mcp.tool(
    name="windows_launch_app",
    annotations={"title": "Launch Application", "readOnlyHint": False, "destructiveHint": False,
                 "idempotentHint": False, "openWorldHint": False},
)
async def windows_launch_app(params: LaunchInput) -> str:
    """Launch an application by executable path, name, or URI.

    For Microsoft Designer use target 'ms-designer:' (Store app URI). For
    classic apps pass the .exe path or name (e.g. 'notepad.exe').

    Returns: confirmation string, or error.
    """
    try:
        subprocess.Popen(f'start "" "{params.target}"', shell=True)
        return f"Launched '{params.target}'. Use windows_list_apps to find its window title."
    except Exception as e:
        return _err(e)


@mcp.tool(
    name="windows_focus_window",
    annotations={"title": "Focus Window", "readOnlyHint": False, "destructiveHint": False,
                 "idempotentHint": True, "openWorldHint": False},
)
async def windows_focus_window(params: WindowInput) -> str:
    """Bring a window to the foreground so it can receive input.

    Returns: confirmation with the matched window title.
    """
    try:
        win = _get_window(params.window_title)
        win.set_focus()
        return f"Focused window: '{win.window_text()}'"
    except Exception as e:
        return _err(e)


@mcp.tool(
    name="windows_get_ui_tree",
    annotations={"title": "Get UI Element Tree", "readOnlyHint": True, "destructiveHint": False,
                 "idempotentHint": True, "openWorldHint": False},
)
async def windows_get_ui_tree(params: TreeInput) -> str:
    """Dump the UI Automation element tree of a window as nested JSON.

    Use this to discover what buttons, menus, and fields an app exposes
    (names, control types, automation IDs) before clicking or typing.
    Keep max_depth small (3-4) on complex apps like Designer.

    Returns: JSON tree of {name, control_type, auto_id, rect, children}.
    """
    try:
        win = _get_window(params.window_title)
        tree = _walk_tree(win, 0, params.max_depth)
        return json.dumps(tree, indent=1)
    except Exception as e:
        return _err(e)


@mcp.tool(
    name="windows_find_elements",
    annotations={"title": "Find UI Elements", "readOnlyHint": True, "destructiveHint": False,
                 "idempotentHint": True, "openWorldHint": False},
)
async def windows_find_elements(params: FindInput) -> str:
    """Search a window's descendants for elements by name regex, control type, or automation ID.

    Faster and more focused than windows_get_ui_tree when you know roughly
    what you're looking for (e.g. name='Save', control_type='Button').

    Returns: JSON list of matching elements with their properties.
    """
    try:
        win = _get_window(params.window_title)
        els = _find_descendants(win, params.name, params.control_type, params.auto_id, params.limit)
        if not els:
            return ("No matching elements. Try windows_get_ui_tree to inspect the window, "
                    "or loosen the name regex.")
        return json.dumps([_element_info(e) for e in els], indent=1)
    except Exception as e:
        return _err(e)


@mcp.tool(
    name="windows_click_element",
    annotations={"title": "Click UI Element", "readOnlyHint": False, "destructiveHint": False,
                 "idempotentHint": False, "openWorldHint": False},
)
async def windows_click_element(params: ClickInput) -> str:
    """Click a UI element found by name regex / control type / automation ID.

    At least one of name, control_type, or auto_id should be provided.
    If multiple elements match, use index to pick one (check matches with
    windows_find_elements first).

    Returns: confirmation with the clicked element's name.
    """
    try:
        if not (params.name or params.control_type or params.auto_id):
            return "Error: provide at least one of name, control_type, auto_id."
        win = _get_window(params.window_title)
        els = _find_descendants(win, params.name, params.control_type, params.auto_id, params.limit)
        if not els:
            return "No matching elements to click. Use windows_find_elements to explore."
        if params.index >= len(els):
            return f"Error: index {params.index} out of range; only {len(els)} matches."
        el = els[params.index]
        win.set_focus()
        if params.double:
            el.double_click_input()
        else:
            el.click_input()
        return f"Clicked '{el.window_text()}' ({getattr(el.element_info, 'control_type', '?')})"
    except Exception as e:
        return _err(e)


@mcp.tool(
    name="windows_type_text",
    annotations={"title": "Type Text", "readOnlyHint": False, "destructiveHint": False,
                 "idempotentHint": False, "openWorldHint": False},
)
async def windows_type_text(params: TypeInput) -> str:
    """Type text into a window, optionally clicking a target element first.

    If name/control_type is given, that element is clicked to focus it before
    typing. Set clear_first=true to replace existing content.

    Returns: confirmation string.
    """
    try:
        win = _get_window(params.window_title)
        win.set_focus()
        if params.name or params.control_type:
            els = _find_descendants(win, params.name, params.control_type, None, 1)
            if not els:
                return "Error: target element not found; typing aborted."
            els[0].click_input()
        if params.clear_first:
            win.type_keys("^a{DELETE}", set_foreground=False)
        win.type_keys(params.text, with_spaces=True, set_foreground=False)
        return f"Typed {len(params.text)} characters."
    except Exception as e:
        return _err(e)


@mcp.tool(
    name="windows_send_keys",
    annotations={"title": "Send Keyboard Shortcut", "readOnlyHint": False, "destructiveHint": False,
                 "idempotentHint": False, "openWorldHint": False},
)
async def windows_send_keys(params: KeysInput) -> str:
    """Send a keyboard shortcut to a window (pywinauto syntax).

    Modifiers: ^ = Ctrl, % = Alt, + = Shift. Examples: '^s' saves, '^z' undoes,
    '{ESC}' escape, '{TAB}', '{ENTER}'.

    Returns: confirmation string.
    """
    try:
        win = _get_window(params.window_title)
        win.set_focus()
        win.type_keys(params.keys, set_foreground=False)
        return f"Sent keys: {params.keys}"
    except Exception as e:
        return _err(e)


@mcp.tool(
    name="windows_screenshot",
    annotations={"title": "Screenshot Window", "readOnlyHint": True, "destructiveHint": False,
                 "idempotentHint": True, "openWorldHint": False},
)
async def windows_screenshot(params: WindowInput) -> Image:
    """Capture a screenshot of a window and return it as a PNG image.

    Use this to verify the result of clicks/typing or to see app state.
    """
    win = _get_window(params.window_title)
    win.set_focus()
    img = win.capture_as_image()
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return Image(data=buf.getvalue(), format="png")


@mcp.tool(
    name="windows_get_element_text",
    annotations={"title": "Read Element Text", "readOnlyHint": True, "destructiveHint": False,
                 "idempotentHint": True, "openWorldHint": False},
)
async def windows_get_element_text(params: FindInput) -> str:
    """Read the text content of matching elements (labels, edit fields, status text).

    Returns: JSON list of {name, control_type, value} for each match.
    """
    try:
        win = _get_window(params.window_title)
        els = _find_descendants(win, params.name, params.control_type, params.auto_id, params.limit)
        if not els:
            return "No matching elements."
        out = []
        for el in els:
            value = None
            try:
                value = el.get_value()
            except Exception:
                try:
                    value = el.texts()
                except Exception:
                    pass
            out.append({
                "name": el.window_text(),
                "control_type": getattr(el.element_info, "control_type", None),
                "value": value,
            })
        return json.dumps(out, indent=1, default=str)
    except Exception as e:
        return _err(e)


if __name__ == "__main__":
    mcp.run()
