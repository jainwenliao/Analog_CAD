#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Workspace composition data (migrated from analogCAD.py create_workspace).

Keeps the original 9 sections / 20 pages, but stores them as data so the new
single-surface window can register them without a tangle of lambdas.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional


@dataclass(frozen=True)
class SectionDef:
    key: str
    title: str
    icon: str = ""


@dataclass(frozen=True)
class PageDef:
    key: str
    title: str
    icon: str = ""
    tooltip: str = ""
    section: str = ""
    kind: str = "placeholder"
    pinned_top: bool = False
    pinned_bottom: bool = False
    extra: dict = field(default_factory=dict)


SECTIONS: List[SectionDef] = [
    SectionDef("verify_rc", "Verify & RC", "verify-color"),
    SectionDef("schematic", "Schematic", "schematic-color"),
    SectionDef("layout", "Layout", "layout-color"),
    SectionDef("simulation", "Simulation", "simulation-color"),
    SectionDef("import", "Import", "import-color"),
    SectionDef("export", "Export", "export-color"),
    SectionDef("regression", "Regression", "regression-color"),
    SectionDef("signoff", "Signoff", "signoff-color"),
    SectionDef("ai", "AI Assistant", "ai-color"),
]

PAGES: List[PageDef] = [
    PageDef("welcome", "Welcome", "home-color", "Welcome to Analog CAD",
            kind="dashboard", pinned_top=True),
    PageDef("pex", "PEX", "emoji-fire", "Post-layout parasitic extraction",
            section="verify_rc", kind="pex",
            extra={"heading": "PEX", "icon": "pex-color"}),
    PageDef("schematic", "Editor", "schematic-editor-color", "Circuit schematic editor",
            section="schematic", kind="placeholder", extra={"heading": "Schematic", "icon": "schematic-color"}),
    PageDef("schematic_netlist", "Netlist", "circuit-color", "Circuit netlist view",
            section="schematic", kind="placeholder", extra={"heading": "Circuit Netlist", "icon": "circuit-color"}),
    PageDef("layout", "Editor", "layout-editor-color", "Physical layout editor",
            section="layout", kind="placeholder", extra={"heading": "Layout", "icon": "layout-color"}),
    PageDef("layout_layers", "Layers", "layers-color", "Layer stack and visibility",
            section="layout", kind="placeholder", extra={"heading": "Layout Layers", "icon": "layers-color"}),
    PageDef("layout_die", "Die", "chip-color", "Chip / die floorplan view",
            section="layout", kind="placeholder", extra={"heading": "Die View", "icon": "chip-color"}),
    PageDef("simulation", "Runs", "simulation-runs-color", "Simulation runs and results",
            section="simulation", kind="placeholder", extra={"heading": "Simulation", "icon": "simulation-color"}),
    PageDef("signoff", "Checks", "signoff-checks-color", "Signoff checks and waivers",
            section="signoff", kind="placeholder", extra={"heading": "Signoff", "icon": "signoff-color"}),
    PageDef("import", "Files", "import-files-color", "Import design data",
            section="import", kind="placeholder", extra={"heading": "Import", "icon": "import-color"}),
    PageDef("import_packages", "Packages", "package-color", "Import PDKs and design packages",
            section="import", kind="placeholder", extra={"heading": "Design Packages", "icon": "package-color"}),
    PageDef("export", "Files", "export-files-color", "Export design data",
            section="export", kind="placeholder", extra={"heading": "Export", "icon": "export-color"}),
    PageDef("regression", "Runs", "regression-runs-color", "Regression test runs and results",
            section="regression", kind="placeholder", extra={"heading": "Regression", "icon": "regression-color"}),
    PageDef("regression_versions", "Versions", "git-branch-color", "Design version control history",
            section="regression", kind="placeholder", extra={"heading": "Version Control", "icon": "git-branch-color"}),
    PageDef("ai_chat", "AI Chat", "chat-color", "AI chat assistant",
            section="ai", kind="chat"),
    PageDef("ai_copilot", "Copilot", "brain-color", "AI pair-programming copilot",
            section="ai", kind="placeholder", extra={"heading": "AI Copilot", "icon": "brain-color"}),
    PageDef("ai_generate", "Generate", "wand-color", "AI-assisted design generation",
            section="ai", kind="placeholder", extra={"heading": "AI Generate", "icon": "wand-color"}),
    PageDef("ai_compute", "Compute", "cpu-color", "AI compute and model runtimes",
            section="ai", kind="placeholder", extra={"heading": "AI Compute", "icon": "cpu-color"}),
    PageDef("preferences", "Setting", "settings-color", "Liquid glass style settings",
            kind="settings", pinned_bottom=True),
]

PAGE_BY_KEY = {page.key: page for page in PAGES}


def pages_for_section(section_key: str) -> List[PageDef]:
    return [page for page in PAGES if page.section == section_key]
