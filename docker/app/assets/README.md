# Assets

Static files the Streamlit wizard serves. `app.css` is read by `streamlit_app.py` at start and
injected into the page. The Streamlit image copies this directory to `/app/assets/`.

No logo is shipped. To add one, place a PNG here and reference it from `streamlit_app.py` with
`st.image(APP_DIR / "assets" / "<file>.png")`.
