def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "version": "0.1.0"}


def test_identity_headers_are_required(client, labelled_incident):
    response = client.post(
        "/api/v1/incidents",
        headers={"Idempotency-Key": "missing-identity"},
        json=labelled_incident,
    )
    assert response.status_code == 401


def test_idempotent_incident_creation(client, acme_headers, labelled_incident):
    first = client.post("/api/v1/incidents", headers=acme_headers, json=labelled_incident)
    second = client.post("/api/v1/incidents", headers=acme_headers, json=labelled_incident)

    assert first.status_code == 201
    assert second.status_code == 201
    assert first.json()["id"] == second.json()["id"]


def test_cross_tenant_incident_is_hidden(client, acme_headers, labelled_incident):
    created = client.post("/api/v1/incidents", headers=acme_headers, json=labelled_incident)
    incident_id = created.json()["id"]
    globex_headers = {"X-Demo-Tenant": "globex", "X-Demo-Role": "oncall"}

    response = client.get(f"/api/v1/incidents/{incident_id}", headers=globex_headers)
    assert response.status_code == 404
