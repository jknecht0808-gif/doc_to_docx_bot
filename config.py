import os
from dotenv import load_dotenv

load_dotenv()


class Settings:
    BOT_TOKEN: str = os.getenv("BOT_TOKEN", "").strip()

    def validate(self) -> None:
        if not self.BOT_TOKEN:
            raise ValueError("Не задано BOT_TOKEN у змінному оточенні або файлі .env")


settings = Settings()