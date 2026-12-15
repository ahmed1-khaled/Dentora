# Dentora Backend (FastAPI)

## Run
```bash
cd backend
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env        # عدّل SECRET_KEY
uvicorn app.main:app --reload
```
- Swagger: http://localhost:8000/docs  (زرار Authorize بعد ما تعمل register/login)
- Tests: `pytest`

## Security model
- كل جدول فيه `doctor_id`، وكل query بتتفلتر بـ `doctor_id` بتاع الدكتور اللي في الـ JWT.
- لو دكتور طلب resource بتاع دكتور تاني بيرجعله 404 (مش 403).
- الصور مش static: بتتخدم من `/api/xrays/{id}/image` بعد فحص الـ token.
