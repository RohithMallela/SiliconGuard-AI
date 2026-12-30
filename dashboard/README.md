# Interactive GitHub Pages dashboard

The static dashboard supports English, Telugu, Hindi, Traditional and Simplified Chinese, Japanese, Korean, Spanish, French, German, Portuguese and Arabic (12 initial languages), with language fallback, right-to-left layout, light/dark themes, milestone search and status filtering. No external translation service, tracking, paid API or server is required.

It reads public workflow metadata from the GitHub REST API and shows an unavailable state when offline/rate-limited. Workflow success is not chip signoff. No fabricated timing or IR values are displayed. The milestone catalogue represents implementation status only; maintain it alongside docs/STATUS.md.

Enable Settings > Pages > Source: GitHub Actions if deployment reports that Pages is not configured. Deployment must be confirmed in the Pages workflow before claiming the site is live. Not all languages or translated technical documentation are provided.

Tests: node --test dashboard/tests/model.test.mjs; node --check dashboard/site/app.mjs.
