"""Rebuild all results and the site. Drafts and reviews in datasheets/ are inputs and stay as they are."""

from pipeline import accuracy, build_site, link, load_fars, load_nbi, profile

for step in (load_fars, load_nbi, profile, link, accuracy, build_site):
    print(f"\n=== {step.__name__} ===")
    step.main()
