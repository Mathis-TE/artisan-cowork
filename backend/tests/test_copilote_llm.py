"""Choix du fournisseur de LLM, sans appel réseau."""
import pytest
from langchain_ollama import ChatOllama
from langchain_openai import ChatOpenAI

from app.copilote.llm import HF_BASE_URL_PAR_DEFAUT, LLMNonConfigure, creer_chat


@pytest.fixture(autouse=True)
def env_vide(monkeypatch):
    for nom in ("LLM_FOURNISSEUR", "LLM_MODEL", "OLLAMA_URL", "LLM_NUM_CTX", "HF_TOKEN", "HUGGINGFACEHUB_API_TOKEN",
                "HF_BASE_URL", "GROQ_API_KEY", "LLM_REASONING_EFFORT", "LLM_MAX_TOKENS", "GEMINI_API_KEY", "GEMINI_MODEL"):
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


def test_huggingface_exige_un_jeton(monkeypatch):
    monkeypatch.setenv("LLM_FOURNISSEUR", "huggingface")
    with pytest.raises(LLMNonConfigure, match="HF_TOKEN"):
        creer_chat()
    monkeypatch.setenv("HF_TOKEN", "hf_cle_de_test")
    chat = creer_chat()
    assert isinstance(chat, ChatOpenAI)
    assert chat.model_name == "Qwen/Qwen4-35B-A3B"
    assert chat.openai_api_base == HF_BASE_URL_PAR_DEFAUT


def test_groq_exige_une_cle(monkeypatch):
    monkeypatch.setenv("LLM_FOURNISSEUR", "groq")
    with pytest.raises(LLMNonConfigure, match="GROQ_API_KEY"):
        creer_chat()
    monkeypatch.setenv("GROQ_API_KEY", "groq_cle_de_test")
    chat = creer_chat()
    assert chat.model_name == "openai/gpt-oss-120b"


def test_fournisseur_inconnu_refuse(monkeypatch):
    monkeypatch.setenv("LLM_FOURNISSEUR", "openai")
    with pytest.raises(LLMNonConfigure, match="ollama, huggingface, groq ou gemini"):
        creer_chat()


def test_nom_du_modele_quel_que_soit_le_fournisseur(monkeypatch):
    from app.copilote.llm import nom_modele

    assert nom_modele(creer_chat()) == "qwen3:8b"
    monkeypatch.setenv("LLM_FOURNISSEUR", "huggingface")
    monkeypatch.setenv("HF_TOKEN", "hf_cle_de_test")
    assert nom_modele(creer_chat()) == "Qwen/Qwen4-35B-A3B"
