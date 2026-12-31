## Summary
<!-- Briefly describe what this PR changes and why. -->

## Type of Change
- [ ] Firmware patch / Thumb-2 blob (`tools/build_patch_blob.py`, `index.html`)
- [ ] Studio UI / UX (`index.html`)
- [ ] Tooling / tests (`tools/`, `tests/`, `.github/`)
- [ ] Documentation (`README.md`, `docs/`)

## Pre-Merge Checklist
- [ ] Ran `python3 tests/verify_repo.py` and confirmed all checks pass
- [ ] **No proprietary vendor binaries** (`*.rbin`, `*.bin`, `*.elf`, `*.exe`, `*.msi`, `FirmwareFile`, `UpdateImage*`) or personal usernames/paths included
- [ ] Followed [`GEMINI.md`](../GEMINI.md) terminology (`Round Dial`, `Left Footswitch`, `Right Footswitch`, **9V wall power** first in hardware checklists, and no `WebMIDI` in user-facing UI/docs)
- [ ] Verified in Edge/Chrome (if changing `index.html`)

## Hardware Testing (if applicable)
- [ ] Tested on physical Sheeran Looper+ (`v2.0.0.16`)
- [ ] Not applicable (docs / tooling / CI only)
- Notes: <!-- e.g., Stage 1A / Final Release, OS/browser, rollback verified -->
