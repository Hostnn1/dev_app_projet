"""Configuration du processus. L'environnement prime sur le fichier local."""

import math
import os
import re
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MODEL = "logistic"
MAX_TEXT = 10000
LEGACY_TEXT = 6000
MAX_BATCH = 10
MAX_BODY = 512 * 1024


@dataclass(frozen=True)
class RagConfig:
    # Le constructeur nu permet aux contrôles hors ligne de rester autonomes.
    enabled: bool = False
    method: str = "lexical"
    url: str = "http://127.0.0.1:11434"
    llm: str = "qwen2.5:3b"
    encoder: str = "bge-m3:latest"
    timeout: float = 45
    embed_timeout: float = 12
    temperature: float = 0
    top_k: int = 3
    lexical: float = 0.20
    semantic: float = 0.60
    hybrid: float = 0.45

    def __post_init__(self):
        if (
            not re.fullmatch(
                r"http://(?:127\.0\.0\.1|localhost|\[::1\]):[0-9]{1,5}", self.url
            )
            or not 1 <= int(self.url.rsplit(":", 1)[1]) <= 65535
        ):
            raise ValueError("Ollama doit rester sur la boucle locale.")
        for name in (self.llm, self.encoder):
            if (
                not re.fullmatch(r"[\w.-]+(?::[\w.-]+)?", name)
                or "cloud" in name.lower()
            ):
                raise ValueError("Modèle local requis.")
        if (
            self.method not in ("lexical", "semantic", "hybrid")
            or not 1 <= self.top_k <= 3
        ):
            raise ValueError("Paramètres de recherche invalides.")
        if (
            not 1 <= self.timeout <= 90
            or not 1 <= self.embed_timeout <= 30
            or not all(
                0 <= x <= 1
                for x in (self.temperature, self.lexical, self.semantic, self.hybrid)
            )
        ):
            raise ValueError("Délai, température ou seuil invalide.")

    @property
    def client_timeout(self):
        return self.timeout + self.embed_timeout + 8

    @classmethod
    def load(cls, env=None):
        if env is None:
            env = {**dotenv_values(ROOT / ".env", interpolate=False), **os.environ}
        flag = env.get("RECLAML_GENERATION", "enabled")
        if flag not in ("enabled", "disabled"):
            raise ValueError("Activation invalide.")
        return cls(
            enabled=flag == "enabled",
            method=env.get("RECLAML_SEARCH", "semantic"),
            llm=env.get("OLLAMA_MODEL", cls.llm),
            encoder=env.get("RECLAML_EMBED_MODEL", cls.encoder),
            url=env.get("OLLAMA_URL", cls.url).rstrip("/"),
            timeout=float(env.get("RECLAML_RAG_TIMEOUT", cls.timeout)),
            embed_timeout=float(env.get("RECLAML_EMBED_TIMEOUT", cls.embed_timeout)),
            temperature=float(env.get("RECLAML_TEMPERATURE", cls.temperature)),
            top_k=int(env.get("RECLAML_TOP_K", cls.top_k)),
            **{
                k: float(env.get("RECLAML_THRESHOLD_" + k.upper(), getattr(cls, k)))
                for k in ("lexical", "semantic", "hybrid")
            },
        )


@dataclass(frozen=True)
class Settings:
    key: str = field(repr=False)
    model: str = DEFAULT_MODEL
    threshold: float = 0.60
    predict_rpm: int = 60
    batch_rpm: int = 10
    ask_rpm: int = 10
    info_rpm: int = 60
    max_text: int = MAX_TEXT
    rag: RagConfig = field(default_factory=RagConfig)

    def __post_init__(self):
        if (
            not re.fullmatch(r"[0-9a-f]{64}", self.key)
            or len(set(self.key)) < 10
            or self.key[:32] == self.key[32:]
        ):
            raise ValueError("Clé locale invalide. Utiliser scripts/key.py.")
        if self.model not in ("sgd", "logistic") or self.max_text not in (
            6000,
            10000,
            15000,
        ):
            raise ValueError("Profil API invalide")
        if not math.isfinite(self.threshold) or not 0 <= self.threshold <= 1:
            raise ValueError("Seuil invalide")
        if any(not 1 <= n <= 100000 for n in self.quotas.values()):
            raise ValueError("Limite de débit invalide")

    @property
    def quotas(self):
        return dict(
            predict=self.predict_rpm,
            batch=self.batch_rpm,
            ask=self.ask_rpm,
            info=self.info_rpm,
            denied=30,
        )

    @classmethod
    def load(cls):
        env = {**dotenv_values(ROOT / ".env", interpolate=False), **os.environ}
        try:
            return cls(
                rag=RagConfig.load(env),
                key=env.get("API_KEY") or "",
                model=env.get("RECLAML_MODEL", DEFAULT_MODEL),
                threshold=float(env.get("RECLAML_THRESHOLD", ".60")),
                **{
                    name + "_rpm": int(
                        env.get("RECLAML_" + name.upper() + "_RPM", default)
                    )
                    for name, default in (
                        ("predict", 60),
                        ("batch", 10),
                        ("ask", 10),
                        ("info", 60),
                    )
                },
            )
        except (ValueError, TypeError):
            raise RuntimeError(
                "Configuration invalide. Vérifier la clé et les options locales."
            ) from None
