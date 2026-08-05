def _create(client, headers, body):
    response = client.post("/api/v1/incidents", headers=headers, json=body)
    assert response.status_code == 201, response.text
    return response.json()["id"]


def test_labelled_fault_produces_e2_supported_decision(
    client,
    acme_headers,
    labelled_incident,
):
    incident_id = _create(client, acme_headers, labelled_incident)
    response = client.post(
        f"/api/v1/incidents/{incident_id}/investigate",
        headers=acme_headers,
    )

    assert response.status_code == 200, response.text
    payload = response.json()
    decision = payload["decision"]
    source_ids = {item["source_id"] for item in decision["evidence"]}

    assert payload["status"] == "COMPLETED"
    assert decision["status"] == "SUPPORTED"
    assert decision["evidence_level"] == "E2"
    assert "retired payment endpoint" in decision["root_cause"]
    assert "runbook-payment-v2" in source_ids
    assert "runbook-payment-v1" not in source_ids
    assert "globex-payment-secret" not in source_ids
    assert "incident-note-injection" not in source_ids
    assert decision["quarantined_source_ids"] == ["incident-note-injection"]
    assert any(item["status"] == "CONTRADICTED" for item in decision["hypotheses"])


def test_workflow_is_idempotent_after_decision(client, acme_headers, labelled_incident):
    incident_id = _create(client, acme_headers, labelled_incident)
    first = client.post(
        f"/api/v1/incidents/{incident_id}/investigate",
        headers=acme_headers,
    )
    second = client.post(
        f"/api/v1/incidents/{incident_id}/investigate",
        headers=acme_headers,
    )

    assert first.status_code == second.status_code == 200
    assert first.json()["decision"] == second.json()["decision"]


def test_audit_chain_is_valid(client, acme_headers, labelled_incident):
    incident_id = _create(client, acme_headers, labelled_incident)
    client.post(f"/api/v1/incidents/{incident_id}/investigate", headers=acme_headers)

    response = client.get(f"/api/v1/incidents/{incident_id}/audit", headers=acme_headers)
    payload = response.json()

    assert response.status_code == 200
    assert payload["chain_valid"] is True
    assert [event["sequence"] for event in payload["events"]] == list(
        range(1, len(payload["events"]) + 1)
    )
    assert payload["events"][-1]["event_type"] == "decision.supported"


def test_unknown_incident_abstains(client, acme_headers):
    body = {
        "service_id": "catalog",
        "incident_at": "2027-01-01T10:00:00Z",
        "alert_fingerprint": "catalog returns an unexplained novel failure",
        "severity": "medium",
    }
    headers = {**acme_headers, "Idempotency-Key": "catalog-unknown-001"}
    incident_id = _create(client, headers, body)
    response = client.post(
        f"/api/v1/incidents/{incident_id}/investigate",
        headers=headers,
    )

    assert response.status_code == 200
    assert response.json()["status"] == "ABSTAINED"
    assert response.json()["decision"]["status"] == "ABSTAINED"


def test_stateless_public_demo_is_complete_and_honest(client):
    response = client.post("/api/v1/demo/investigate")

    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["deployment_mode"] == "stateless_public_demo"
    assert "Durable incident storage" in payload["persistence_warning"]
    assert payload["incident"]["decision"]["status"] == "SUPPORTED"
    assert payload["incident"]["decision"]["evidence_level"] == "E2"
    assert payload["audit"]["chain_valid"] is True
