# ReelParity

Check a camera offload against two drives in one pass over the card.
A clip can have the right name and size and still contain different bytes.
ReelParity streams SHA-256 checksums locally and identifies which backup needs attention.

## Run

Use Python 3.9+ on macOS or Linux. No packages, accounts or network access required.
Finish copying first. Select matching folder levels, including any sidecars you need.

```sh
python3 reelparity.py "/Volumes/CARD/PRIVATE" "/Volumes/SSD/Day1/PRIVATE" "/Volumes/RAID/Day1/PRIVATE"
```

One backup works too. Each backup is checked against the source by exact relative path.
Example output for a damaged copy:

```text
Backup 1 'SSD' — 2/2 matched
Backup 2 'RAID' — 1/2 matched
  content      'CLIP/C0001.MP4'
MISMATCH
```

Re-copy the affected file from a trusted original and repeat the full scan.
Use `--json` for scripts. Backup results follow argument order.
Diagnostics go to stderr. Only consume a complete report with exit 0 or 1.

| Exit | Meaning |
| --- | --- |
| 0 | Every source file matched in each destination. Extra destination files are listed separately. |
| 1 | Missing file, size or content difference, or a shared file at the same relative path (hard link). |
| 2 | Incomplete check, such as an unreadable file, empty source, symlink inside a tree, overlapping roots or detected change. |
| 130 | Interrupted. Run again from the beginning. |

## Scope

Reads all regular files including hidden files. Never copies, deletes or formats media.
Empty directories, permissions, extended attributes and timestamps are outside the content comparison.
Keep folders idle. The final inventory catches common changes but cannot provide an atomic snapshot.
A match cannot establish that the original plays correctly or that backups reside on independent devices.
Keep independent backups and review your footage before reusing a card.
Reports include filenames. Remove private details before sharing.

## Contribute

Run `python3 -m unittest -v` in this directory. Use synthetic files for bug reports.
Include your OS, Python version, anonymized folder layout and expected exit code.
Regression tests for removable drives and cross-platform filename handling are welcome.
