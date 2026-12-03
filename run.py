#!/usr/bin/env python3
"""Entry point. Examples:

    python3 run.py list
    python3 run.py show unit
    python3 run.py run ba --target ../my-app --input docs/req.md --dry-run
"""

from harness.cli import main

if __name__ == '__main__':
    raise SystemExit(main())
