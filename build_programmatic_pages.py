#!/usr/bin/env python3
"""Legacy entry point — delegates to generate_seo_pages.py (fixed schema,
correct canonical domain, sitemap index)."""
import runpy, sys
if __name__ == "__main__":
    sys.argv = ["generate_seo_pages.py"] + sys.argv[1:]
    runpy.run_path("generate_seo_pages.py", run_name="__main__")
