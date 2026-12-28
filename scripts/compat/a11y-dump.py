#!/usr/bin/env python3
"""Walk the accessibility tree the way a screen reader sees it and count what has a name.

Runs as the app's user on the app's session bus and prints JSON for checks/accessibility.py.
A name is the node's own accessible name, or the text of the label it is tied to.
"""
import json
import time

import pyatspi

MAX_NODES = 20000
MAX_SECONDS = 90
INTERACTIVE = {"push button", "button", "toggle button", "check box", "radio button", "switch", "menu", "menu item",
               "check menu item", "radio menu item", "entry", "password text", "combo box", "spin button", "slider",
               "link", "page tab", "push button menu"}


def named(node):
    if (node.name or "").strip():
        return True
    for relation in node.getRelationSet():
        if relation.getRelationType() == pyatspi.RELATION_LABELLED_BY:
            return any((relation.getTarget(i).name or "").strip() for i in range(relation.getNTargets()))
    return False


started = time.monotonic()
apps, roles, nodes, unreadable, truncated = [], {}, 0, 0, False
todo = []
for app in pyatspi.Registry.getDesktop(0):
    if app is None:
        continue
    apps.append({"name": app.name or "", "toolkit": getattr(app, "toolkitName", "") or ""})
    todo.append((app, 0))
while todo:
    if nodes >= MAX_NODES or time.monotonic() - started > MAX_SECONDS:
        truncated = True
        break
    node, depth = todo.pop()
    nodes += 1
    try:
        role = node.getRoleName()
        if role in INTERACTIVE:
            count = roles.setdefault(role, {"total": 0, "named": 0})
            count["total"] += 1
            count["named"] += named(node)
        if depth < 200:
            todo += [(child, depth + 1) for child in node if child is not None]
    except Exception:  # noqa: BLE001 - a node can vanish while it is being read
        unreadable += 1
print(json.dumps({"applications": apps, "nodes": nodes, "unreadable": unreadable, "truncated": truncated, "roles": roles}))
