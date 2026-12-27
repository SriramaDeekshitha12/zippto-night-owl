# Zippto Night Owl
- `queries.sql`: cleaning and the 12 questions (DuckDB)
- `analysis.py`: unit economics, experiment, forecast; builds `data/`
- `app.py`: Streamlit dashboard
- `report.pdf`, `cfo_memo.pdf`, `answers.md`

Reproduce: `pip install duckdb pandas scipy streamlit pyarrow`, then `python analysis.py <folder with the raw files>` and `streamlit run app.py`.

Built with AI assistance (Claude); see the report, section M7.
