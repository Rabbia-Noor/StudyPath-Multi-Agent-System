"""Central configuration for StudyPath.

Everything is environment-driven with safe defaults so the project runs
out-of-the-box: `uvicorn app.main:app` + `streamlit run app/frontend/streamlit_app.py`.
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="STUDYPATH_",
        env_file=str(PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "StudyPath"
    env: str = "development"

    # --- surfaces ---
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    public_url: str = "http://localhost:8000"
    a2a_url: str = "http://localhost:8001"

    # --- security ---
    jwt_secret: str = "studypath-dev-secret-change-me"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 60 * 24 * 7

    # --- storage ---
    db_url: str = f"sqlite:///{PROJECT_ROOT / 'data' / 'studypath.db'}"
    upload_dir: str = str(PROJECT_ROOT / "data" / "uploads")

    # --- transport between LangGraph nodes and MCP tools ---
    mcp_transport: str = "inprocess"  # inprocess | mcp
    mcp_servers: dict[str, str] = Field(
        default_factory=lambda: {
            "agent1": "http://localhost:8101/mcp",
            "agent2": "http://localhost:8102/mcp",
        }
    )

    # --- Agent 1 data source ---
    research_mode: str = "catalog"  # catalog | live
    tavily_api_key: str = ""
    jina_api_key: str = ""

    # --- LLM (optional) ---
    llm_base_url: str = "https://api.openai.com/v1"
    llm_api_key: str = ""
    llm_model: str = "gpt-4o-mini"
    llm_timeout_seconds: float = 25.0

    # --- runtime tuning ---
    enable_llm: bool = True
    llm_cache_ttl_seconds: int = 3600

    @property
    def llm_enabled(self) -> bool:
        return self.enable_llm and bool(self.llm_api_key)

    @property
    def data_dir(self) -> Path:
        return PROJECT_ROOT / "data"

    @property
    def upload_path(self) -> Path:
        p = Path(self.upload_dir)
        p.mkdir(parents=True, exist_ok=True)
        return p

    def model_post_init(self, __context) -> None:  # noqa: D105
        # Support `STUDYPATH_MCP_SERVERS='{"agent1": "..."}'`
        if isinstance(self.mcp_servers, str):
            try:
                self.mcp_servers = json.loads(self.mcp_servers)
            except json.JSONDecodeError:
                self.mcp_servers = {}


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
