from starlette.testclient import TestClient


def test_agentcore_contract(monkeypatch):
    import keysai.app as app_module

    class StubAgent:
        def handle_turn(self, payload):
            return {"reply": f"echo {payload['text']}", "action": "continue", "session": payload["session_id"]}

    monkeypatch.setattr(app_module, "_agent", StubAgent())
    client = TestClient(app_module.app)
    assert client.get("/ping").status_code == 200
    resp = client.post("/invocations", json={"text": "hi"},
                       headers={"X-Amzn-Bedrock-AgentCore-Runtime-Session-Id": "s" * 40})
    assert resp.status_code == 200
    assert resp.json() == {"reply": "echo hi", "action": "continue", "session": "s" * 40}


def test_agent_errors_become_escalations(monkeypatch):
    import keysai.app as app_module

    class Broken:
        def handle_turn(self, payload):
            raise RuntimeError("boom")

    monkeypatch.setattr(app_module, "_agent", Broken())
    body = TestClient(app_module.app).post("/invocations", json={"session_id": "x" * 40, "text": "hi"}).json()
    assert body["action"] == "escalate"
