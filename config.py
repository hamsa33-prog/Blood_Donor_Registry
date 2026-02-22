import os
from dotenv import load_dotenv

load_dotenv()


class Config:
    # Flask Secret Key
    SECRET_KEY = os.getenv("SECRET_KEY", "supersecretkey")

    # Supabase
    SUPABASE_URL = os.getenv("SUPABASE_URL")
    SUPABASE_KEY = os.getenv("SUPABASE_KEY")

    # Session Settings (Optional but Professional)
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SECURE = False   # Make True in production (HTTPS)
    PERMANENT_SESSION_LIFETIME = 3600  # 1 hour
