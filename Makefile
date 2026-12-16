.PHONY: install data db test api dashboard report
install: ; pip install -r requirements.txt
data:    ; python data/generate_data.py
db:      ; python -m database.load_data
test:    ; pytest -q
api:     ; uvicorn backend.main:app --reload
dashboard: ; streamlit run dashboard/dashboard.py
report:  ; python scripts/generate_sample_reports.py
