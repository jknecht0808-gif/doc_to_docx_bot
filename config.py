import os
from dataclasses import dataclass
from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Settings:
    BOT_TOKEN: str = os.getenv("BOT_TOKEN", "").strip()
    GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "").strip()
    GEMINI_MODEL: str = os.getenv("GEMINI_MODEL", "gemini-3.8-flash").strip()

    def validate(self) -> None:
        if not self.BOT_TOKEN:
            raise ValueError("Не задано BOT_TOKEN у .env або змінних середовища.")
        if not self.GEMINI_API_KEY:
            raise ValueError("Не задано GEMINI_API_KEY у .env або змінних середовища.")


settings = Settings()
