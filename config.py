import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://user:password@localhost:5432/personal_assistant")
    GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY")
    
    # Default percentages if not found in DB (fallback)
    DEFAULT_SPLIT = {
        "user1": 0.6,
        "user2": 0.4
    }
