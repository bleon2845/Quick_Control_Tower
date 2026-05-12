import os
from dotenv import load_dotenv

load_dotenv()

BASE_URL = os.getenv("BASE_URL", "").rstrip("/")
API_KEY = os.getenv("API_KEY", "")

if not BASE_URL:
    raise ValueError("BASE_URL no está configurado en el archivo .env")

if not API_KEY:
    raise ValueError("API_KEY no está configurado en el archivo .env")



