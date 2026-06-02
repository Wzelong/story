import os
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ENV_FILE = Path(__file__).resolve().parents[2] / ".env.local"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ENV_FILE, extra="ignore")

    google_genai_use_vertexai: bool = False
    google_cloud_project: str = ""
    google_cloud_location: str = "us-central1"
    google_api_key: str = ""

    mongodb_uri: str = ""
    mongodb_db: str = "sample_mflix"
    mongodb_vector_collection: str = "embedded_movies"
    mongodb_vector_index: str = "vector_index"


settings = Settings()


def _export_google_env() -> None:
    os.environ.setdefault(
        "GOOGLE_GENAI_USE_VERTEXAI", str(settings.google_genai_use_vertexai).upper()
    )
    for key, value in {
        "GOOGLE_CLOUD_PROJECT": settings.google_cloud_project,
        "GOOGLE_CLOUD_LOCATION": settings.google_cloud_location,
        "GOOGLE_API_KEY": settings.google_api_key,
    }.items():
        if value:
            os.environ.setdefault(key, value)


_export_google_env()
