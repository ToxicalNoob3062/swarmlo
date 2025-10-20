dev:
	uvicorn main:app --reload --host 0.0.0.0 --port 54321
install:
	pip install -r requirements.txt
