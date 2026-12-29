# GitHub
**Name:** airstream
**Description:** Incremental air-quality pipeline and dashboard for Indian cities: Python, PostgreSQL, dbt, Streamlit.
**Topics:** data-engineering, etl, elt, postgresql, dbt, python, data-warehouse, air-quality, data-quality, streamlit

    git init
    git add .
    git status          # confirm .env is NOT listed
    git commit -m "AirStream 1.1: air-quality pipeline, warehouse and dashboard"
    git branch -M main
    git remote add origin https://github.com/<your-username>/airstream.git
    git push -u origin main

After pushing, open the Actions tab. The CI workflow has not been run yet.
Once CI passes: `git tag v1.1` then `git push origin v1.1`.
