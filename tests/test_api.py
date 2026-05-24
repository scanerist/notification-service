from __future__ import annotations


def test_post_notification_creates_queued_record(client, monkeypatch) -> None:
    sent_tasks = []

    def fake_send_task(self, name, kwargs=None, queue=None):
        sent_tasks.append({"name": name, "kwargs": kwargs, "queue": queue})

    monkeypatch.setattr("app.application.use_cases.create_notification.Celery.send_task", fake_send_task)

    response = client.post(
        "/api/v1/notifications",
        json={"type": "email", "recipient": "user@example.com", "subject": "Hi", "message": "Hello"},
    )

    assert response.status_code == 201
    data = response.get_json()
    assert data["id"]
    assert data["status"] == "queued"
    assert len(sent_tasks) == 1


def test_get_notification_by_id(client, monkeypatch) -> None:
    monkeypatch.setattr("app.application.use_cases.create_notification.Celery.send_task", lambda *args, **kwargs: None)
    created = client.post(
        "/api/v1/notifications",
        json={"type": "telegram", "recipient": "@username", "message": "Hello"},
    ).get_json()

    response = client.get(f"/api/v1/notifications/{created['id']}")

    assert response.status_code == 200
    data = response.get_json()
    assert data["id"] == created["id"]
    assert data["status"] == "queued"


def test_list_notifications_with_pagination_and_filter(client, monkeypatch) -> None:
    monkeypatch.setattr("app.application.use_cases.create_notification.Celery.send_task", lambda *args, **kwargs: None)
    client.post("/api/v1/notifications", json={"type": "sms", "recipient": "+79991234567", "message": "One"})
    client.post("/api/v1/notifications", json={"type": "telegram", "recipient": "@username", "message": "Two"})

    response = client.get("/api/v1/notifications?status=queued&limit=1&offset=0")

    assert response.status_code == 200
    data = response.get_json()
    assert len(data["items"]) == 1
    assert data["meta"]["total"] == 2
    assert data["meta"]["limit"] == 1
    assert data["meta"]["offset"] == 0
