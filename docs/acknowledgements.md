# Acknowledgements & Project Changes Record

---

## 1. Languages, Libraries & Outside Code

- **Language:** Python 3 (standard library only — no third-party packages or parser generators such as Flex/Bison/PLY are required to run ClearBlock).
- **Python Standard Library Modules Used:**
  - `argparse`, `dataclasses`, `enum`, `http.server`, `json`, `pathlib`, `re`, `subprocess`, `sys`, `typing`, `unittest`, `webbrowser`.
- **Outside Code:** None. All 7 compiler phases, parsing theory demos, and the virtual machine were written specifically for ClearBlock.

---

## 2. Acknowledgement of AI Tools

An AI coding assistant was used throughout the 14-day build to:
- Explain compiler concepts (`FIRST`/`FOLLOW`, LR conflicts, S-/L-attributed SDDs, liveness, LICM safety, register spilling) before implementation.
- Draft documentation, review edge cases, structure modular Python code across the 7 phases, and author automated `unittest` suites.
- Every phase's specific AI usage is logged in `docs/day01_notes.md` through `docs/day14_notes.md`.

---

## 3. Written Record of Teacher's Project Updates

- **Work Mode:** Updated from group project to **solo implementation** (building all 7 phases in Python 3 without external generators so every function can be explained in the individual viva).
- **Extended Deadline:** Target completion scheduled for **18 December 2026** (confirm any local extension updates with course announcements).
- **Viva & AI Policy:** Individual viva understanding carries primary weight (70% per brief; verify locally if adjusted), and all AI tool usage is transparently documented here and in daily logs.
