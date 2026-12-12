from conftest import login

CITIZEN, LAWYER, ADMIN = "citizen@aijudge.kz", "lawyer@aijudge.kz", "admin@aijudge.kz"


def test_health(client):
    assert client.get("/api/health").json() == {"status": "ok"}


def test_login_ok_and_bad_password(client):
    r = client.post("/api/auth/login", json={"email": CITIZEN, "password": "demo"})
    assert r.status_code == 200 and r.json()["user"]["role"] == "citizen"
    assert client.post("/api/auth/login", json={"email": CITIZEN, "password": "wrong"}).status_code == 401


def test_requires_token(client):
    assert client.get("/api/requests").status_code == 401


def test_rbac_visibility(client):
    h = login(client, CITIZEN)
    ids = {r["id"] for r in client.get("/api/requests", headers=h).json()}
    assert {"REQ-1041", "REQ-1043"} <= ids and "REQ-1042" not in ids
    assert client.get("/api/requests/REQ-1042", headers=h).status_code == 403  # someone else's case
    assert client.get("/api/requests", headers=login(client, ADMIN)).json() == []  # admin sees no content
    assert client.get("/api/requests/REQ-1041", headers=login(client, ADMIN)).status_code == 403


def test_hybrid_search_finds_labour_code(client):
    h = login(client, CITIZEN)
    r = client.get("/api/legal/search", params={"q": "Мне не выплачивают зарплату уже два месяца"}, headers=h).json()
    assert r["area"] == "labor" and not r["insufficient"]
    assert r["citations"][0]["chunk"]["id"] == "lc-113"


def test_abstains_on_unrelated_question(client):
    h = login(client, CITIZEN)
    r = client.get("/api/legal/search", params={"q": "Can my neighbour's dog be dangerous under international maritime law?"},
                   headers=h).json()
    assert r["insufficient"] is True


def test_create_request_flow(client):
    h = login(client, CITIZEN)
    r = client.post("/api/requests", headers=h, data={
        "title": "Unpaid wages", "language": "ru",
        "question": "Мне не выплачивают зарплату уже два месяца, работодатель говорит подождать."},
        files=[("files", ("note.txt", b"salary delay two months", "text/plain"))])
    assert r.status_code == 200
    req = client.get(f"/api/requests/{r.json()['id']}", headers=h).json()
    assert req["status"] == "ready" and req["area"] == "labor"
    assert req["result"]["citations"] and req["documents"][0]["method"] == "native"
    # follow-up chat
    m = client.post(f"/api/requests/{req['id']}/messages", headers=h, json={"text": "Какой срок?"}).json()
    assert [c["author"] for c in m["chat"]] == ["user", "assistant"]


def test_rejects_bad_file_type(client):
    h = login(client, CITIZEN)
    r = client.post("/api/requests", headers=h, data={"question": "test question here"},
                    files=[("files", ("virus.exe", b"x", "application/octet-stream"))])
    assert r.status_code == 400


def test_specialist_review(client):
    h = login(client, LAWYER)
    assert {r["id"] for r in client.get("/api/requests", headers=h).json()} >= {"REQ-1042", "REQ-1043"}
    r = client.patch("/api/cases/REQ-1042/review", headers=h,
                     json={"notes": "checked", "verified": ["lc-113"], "state": "approved"}).json()
    assert r["status"] == "ready" and r["reviewState"] == "approved"
    # a citizen must not be able to do this
    assert client.patch("/api/cases/REQ-1042/review", headers=login(client, CITIZEN), json={"notes": "x"}).status_code == 403


def test_admin_roles_and_audit(client):
    h = login(client, ADMIN)
    users = client.put("/api/admin/users/u4/role", headers=h, json={"role": "specialist"}).json()
    assert next(u for u in users if u["id"] == "u4")["role"] == "specialist"
    audit = client.get("/api/admin/audit", headers=h).json()
    assert any(a["action"] == "ROLE_CHANGE" for a in audit)
    assert client.get("/api/admin/audit", headers=login(client, CITIZEN)).status_code == 403
