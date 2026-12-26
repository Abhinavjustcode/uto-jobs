#!/usr/bin/env python3
"""Legacy entry point — the real SEO generator is generate_seo_pages.py.
Kept so old commands/workflows keep working with the fixed schema."""
import runpy, sys
if __name__ == "__main__":
    sys.argv = ["generate_seo_pages.py"] + sys.argv[1:]
    runpy.run_path("generate_seo_pages.py", run_name="__main__")
