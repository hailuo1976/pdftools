"""应用配置(pydantic-settings)。

所有运行期参数从这里读取,避免在代码里硬编码路径/数值。
"""

from __future__ import annotations

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # 数据库
    database_url: str = "sqlite+aiosqlite:///./data/app.db"

    # 上传与持久化目录
    upload_dir: str = "./uploads"

    # 并发上限:同时运行的解析任务数
    max_concurrent_tasks: int = 4

    # CORS 允许来源
    cors_origins: str = "http://localhost:5173,http://localhost:3000"

    # 单文件大小上限(MB);PRD §3.1.1 要求 ≥ 200MB
    max_upload_mb: int = 256

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def upload_path(self) -> Path:
        p = Path(self.upload_dir)
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def database_path(self) -> Path:
        """从 database_url 推导 sqlite 文件路径,确保父目录存在。"""
        url = self.database_url
        if ":///" in url:
            file_part = url.split(":///", 1)[1]
        else:
            file_part = "app.db"
        p = Path(file_part)
        p.parent.mkdir(parents=True, exist_ok=True)
        return p


settings = Settings()
