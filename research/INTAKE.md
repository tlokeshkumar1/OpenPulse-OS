# Firmware evidence intake

Keep originals offline in a private directory outside Git. Omit names, accounts, addresses, serials, tokens, health data and device-specific secrets from reports. Do not commit binaries or full captures. Ignore rules are only a convenience.

For an already supplied local file, use the following read-only command.

```sh
python research/review.py --inspect /path/to/authorized-local-file
```

The tool reads a regular file up to 128 MiB, hashes it in chunks and checks the first bytes for ZIP, gzip, XZ or ELF. It never extracts, executes or transfers content. The prefix is only a hint. A SHA-256 digest supports repeatability and must be compared against an independently trusted reference to establish provenance. Keep the output local until reviewed.

## Copy for each observation

- Source ID, kind, owner, permitted use, public citation or private reference, date, document revision, page or section
- Product, market, exact hardware revision and firmware build, with an explicit unknown for each missing item
- Direct observation, precise scope, competing explanations, disconfirming evidence and independent corroboration
- Reviewer, decision, unresolved questions and next non-invasive evidence needed
- For a package, include byte length, SHA-256, prefix hint, vendor manifest reference, full or delta, required base build, target component and vendor authentication result
- For boot or memory, include documented boot owner, region name, address units, start, length, permissions, reserved ranges and recovery dependencies

Only after review, add an answer under the relevant key in `verified_answers` with this shape. The example is a template, not a finding.

```json
{
  "value": "<precise claim>",
  "revision": "<documented PCB revision>",
  "sources": ["<technical source ID>", "<independent technical source ID>"],
  "reviewer": "<review reference>"
}
```

Accepted technical source kinds are `board observation`, `vendor technical document` and `authorized artifact analysis`. Record scope and limits for each. If sources conflict, leave the question open.
