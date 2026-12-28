# Agent instructions

- Python 3.11+, standard library by default. Keep protocol, commands, client, transport and CLI separate.
- Read docs/PROTOCOL.md, docs/CLI.md and docs/ROADMAP.md before editing.
- Start device interactions with `ditoo capabilities`, then `--dry-run`. Require explicit device address for live operations.
- Treat `status: sent` as transmission, not device confirmation. Read back when supported. Never claim hardware verification based on offline tests.
- Do not start recording/streaming without explicit user consent. Do not silently change unrelated karaoke fields. Do not retry mutations automatically.
- Do not guess command IDs or payloads. Document evidence at command-builder level and keep unsupported capabilities marked planned.
- Never commit the APK, proprietary source/assets, Bluetooth addresses, logs with personal information or firmware.
- Preserve JSON output and stable exit codes. Add tests for wire vectors, failures and transport mocks. Run `python -m unittest discover -s tests -v` after editable install.
- No firmware updates, factory resets, arbitrary raw sends or network service in the initial public CLI.
