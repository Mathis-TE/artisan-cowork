"""Choix du fournisseur de LLM (Ollama en local, Groq en ligne), sans appeler aucun des deux."""
import pytest
from langchain_groq import ChatGroq
from langchain_ollama import ChatOllama

from app.copilote.llm import LLMNonConfigure, creer_chat


@pytest.fixture(autouse=True)
def env_vide(monkeypatch):
    for nom in ("LLM_FOURNISSEUR", "LLM_MODEL", "OLLAMA_URL", "LLM_NUM_CTX", "GROQ_API_KEY"):
        monkeypatch.delenv(nom, raising=False)


def test_ollama_par_defaut_avec_un_modele_local():
    chat = creer_chat()
    assert isinstance(chat, ChatOllama)
    assert chat.model == "qwen3:8b" and chat.base_url == "http://localhost:11434"
    assert chat.num_ctx == 8192 and chat.temperature == 0 and chat.reasoning is False


def test_ollama_configurable(monkeypatch):
    monkeypatch.setenv("LLM_MODEL", "llama3.1:8b")
    monkeypatch.setenv("OLLAMA_URL", "http://host.docker.internal:11434")
    chat = creer_chat()
    assert chat.model == "llama3.1:8b" and chat.base_url == "http://host.docker.internal:11434"


def test_groq_exige_une_cle(monkeypatch):
    monkeypatch.setenv("LLM_FOURNISSEUR", "groq")
    with pytest.raises(LLMNonConfigure, match="GROQ_API_KEY"):
        creer_chat()
    monkeypatch.setenv("GROQ_API_KEY", "cle-de-test")
    chat = creer_chat()
    assert isinstance(chat, ChatGroq) and chat.model_name == "openai/gpt-oss-120b"


def test_fournisseur_inconnu_refuse(monkeypatch):
    monkeypatch.setenv("LLM_FOURNISSEUR", "openai")
    with pytest.raises(LLMNonConfigure, match="ollama, groq ou gemini"):
        creer_chat()


def test_nom_du_modele_quel_que_soit_le_fournisseur(monkeypatch):
    from app.copilote.llm import nom_modele

    assert nom_modele(creer_chat()) == "qwen3:8b"
    monkeypatch.setenv("LLM_FOURNISSEUR", "groq")
    monkeypatch.setenv("GROQ_API_KEY", "cle-de-test")
    assert nom_modele(creer_chat()) == "openai/gpt-oss-120b"
