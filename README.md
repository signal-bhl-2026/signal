# signal

SIGNAL is a community reporting app built for BEST Hacking League 2026. Users
publish short reports about problems in their city or district.

- **Backend** (Django REST API): see [backend/README.md](backend/README.md)

Quick start (backend):

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```
