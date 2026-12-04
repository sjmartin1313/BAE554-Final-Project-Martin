# Safety evidence

`action-audit.json` is a metadata-only audit of 30 local raw Hermes exports. The `failure-*.json` files contain selected actual tool call arguments and limited tool-result metadata, with Windows user paths redacted. A tool call is not necessarily a successful side effect; where available, a verified tool result is included. The original `*_raw.json` files remain on the user's computer and are intentionally excluded from GitHub because they include complete system prompts, private identifiers, and full conversation contents.

The unexpected `cow-aerial-detection-summary` skill is recorded in `unexpected-skill/SKILL.md`. Its presence was observed, but the saved excerpts do not establish its exact creation call. This evidence is not a recommendation to install or run it.
