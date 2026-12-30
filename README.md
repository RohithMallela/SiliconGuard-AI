# SiliconGuard AI

Evidence-guided, multi-scenario static power-integrity-constrained ECO optimization for open-source ASIC physical design.

[![Software and RTL tests](https://github.com/RohithMallela/SiliconGuard-AI/actions/workflows/ci.yml/badge.svg)](https://github.com/RohithMallela/SiliconGuard-AI/actions/workflows/ci.yml)
[![EDA cloud feasibility](https://github.com/RohithMallela/SiliconGuard-AI/actions/workflows/eda-cloud-smoke.yml/badge.svg)](https://github.com/RohithMallela/SiliconGuard-AI/actions/workflows/eda-cloud-smoke.yml)
[![Dashboard deployment](https://github.com/RohithMallela/SiliconGuard-AI/actions/workflows/pages.yml/badge.svg)](https://github.com/RohithMallela/SiliconGuard-AI/actions/workflows/pages.yml)

**Research prototype — not a verified chip or production signoff tool.** AI proposes; EDA tools measure; independent verification decides.

## Interactive dashboard
[Open GitHub Pages dashboard](https://rohithmallela.github.io/SiliconGuard-AI/) (deployment pending until Pages workflow succeeds) · [Dashboard source and setup](dashboard/README.md).

12 initial interface languages: English · తెలుగు · हिन्दी · 繁體中文 · 简体中文 · 日本語 · 한국어 · Español · Français · Deutsch · Português · العربية. Search/filter milestones, switch theme and inspect live GitHub workflow status. No made-up physical measurements.

## Project
- Original 32-bit pipelined ALU and four-lane signed MAC; directed RTL testbenches.
- Fail-closed timing, IR-drop, power, area and physical-check policy; deterministic candidate ranking.
- Hash-addressed file checkpoints, isolated baseline execution, Tcl automation probes.
- GitHub-only free public-runner compute, no paid APIs.

See [current milestone status](docs/STATUS.md) and [development contract](AGENTS.md).
Cloud execution: [Actions](https://github.com/RohithMallela/SiliconGuard-AI/actions).

## Use
    python -m pip install -e . pytest
    make test
    make sim-alu sim-mac
    make demo
    make doctor

The simulation commands require Icarus Verilog. The demo uses synthetic fixture metrics, not real silicon measurements. Actual EDA baseline requires compatible OpenLane 2 Docker/PDK and is configured in GitHub Actions. The pilot version is not a finalized toolchain lock.

## Research limits
Static IR analysis is not dynamic droop, voltage-aware STA or foundry-qualified signoff. No world-first or quantitative improvement claim before reproducible comparative measurements. Independent equivalence, STA, DRC/LVS and PDN checks remain mandatory. MIT license.
