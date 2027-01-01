from unittest.mock import patch

import pytest
import requests


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("CHAT_PROVIDER", "ollama")
    monkeypatch.setenv("API_MODEL", "deepseek-r1:1.5b")
    monkeypatch.setenv("API_URL", "https://example.invalid/v1")
    from app import create_app

    app = create_app()
    app.config["TESTING"] = True
    with app.test_client() as client:
        yield client


@pytest.fixture
def post():
    with patch("requests.Session.post", autospec=True) as mock:
        mock.return_value.status_code = 200
        yield mock


def test_chatbot_response(client, post):
    post.return_value.json.return_value = {"message": {"content": " Olá! "}}
    response = client.post("/api/chat", json={"message": "Olá"})
    assert response.status_code == 200
    assert response.get_json() == {"response": " Olá! "}
    post.assert_called_once()
    session, url = post.call_args.args
    assert not session.trust_env
    assert url == "http://127.0.0.1:11434/api/chat"
    assert post.call_args.kwargs["allow_redirects"] is False
    assert post.call_args.kwargs["json"] == {
        "model": "deepseek-r1:1.5b",
        "messages": [{"role": "user", "content": "Olá"}],
        "stream": False,
    }


def test_troca_de_modelo(client, monkeypatch):
    from app.chatapi import ChatAPIProvider, OllamaChatAPI

    monkeypatch.setenv("API_MODEL", "llama3.3")
    provider = ChatAPIProvider.get(" Ollama ")
    assert isinstance(provider, OllamaChatAPI)
    assert provider.model == "llama3.3"
    monkeypatch.delenv("API_MODEL")
    with pytest.raises(ValueError, match="API_MODEL"):
        ChatAPIProvider.get("ollama")


@pytest.mark.parametrize("status", [307, 404, 500])
def test_erro_do_ollama(client, post, status):
    post.return_value.status_code = status
    response = client.post("/api/chat", json={"message": "Olá"})
    assert response.status_code == 500
    assert "Ollama" in response.get_json()["error"]
    post.assert_called_once()


@pytest.mark.parametrize("data", [None, {}, {"message": {"content": ""}}])
def test_resposta_invalida(client, post, data):
    post.return_value.json.return_value = data
    assert client.post("/api/chat", json={"message": "Olá"}).status_code == 500


def test_timeout_sem_reenvio(client, post):
    post.side_effect = requests.Timeout()
    assert client.post("/api/chat", json={"message": "Olá"}).status_code == 500
    post.assert_called_once()
