from fastapi.testclient import TestClient

from app.main import create_app


def make_client(tmp_path) -> TestClient:
    return TestClient(create_app(tmp_path / "notes.db"))


def create_note(client: TestClient, **overrides):
    payload = {"title": "First note", "content": "Hello", **overrides}
    response = client.post("/api/notes", json=payload)
    assert response.status_code == 200
    return response.json()


def test_home_and_create_note_with_sequelize_compatible_fields(tmp_path):
    with make_client(tmp_path) as client:
        assert client.get("/").json() == {"message": "Welcome to Notes API."}

        note = create_note(client)

    assert note["id"] == 1
    assert note["title"] == "First note"
    assert note["content"] == "Hello"
    assert note["published"] is False
    assert note["createdAt"].endswith("Z")
    assert note["updatedAt"].endswith("Z")


def test_create_requires_a_title(tmp_path):
    with make_client(tmp_path) as client:
        response = client.post("/api/notes", json={"content": "Untitled"})

    assert response.status_code == 400
    assert response.json() == {"message": "Content can not be empty!"}


def test_list_filter_and_published_routes(tmp_path):
    with make_client(tmp_path) as client:
        draft = create_note(client, title="Shopping list")
        published = create_note(client, title="Published list", published=True)

        assert client.get("/api/notes").json() == [draft, published]
        assert client.get("/api/notes", params={"title": "Shopping"}).json() == [draft]
        assert client.get("/api/notes/published").json() == [published]


def test_get_update_and_delete_note(tmp_path):
    with make_client(tmp_path) as client:
        note = create_note(client)
        assert client.get(f"/api/notes/{note['id']}").json() == note

        updated = client.put(
            f"/api/notes/{note['id']}", json={"title": "Renamed", "published": True}
        )
        assert updated.status_code == 200
        assert updated.json() == {"message": "Note was updated successfully."}
        fetched = client.get(f"/api/notes/{note['id']}").json()
        assert fetched["title"] == "Renamed"
        assert fetched["published"] is True

        deleted = client.delete(f"/api/notes/{note['id']}")
        assert deleted.json() == {"message": "Note was deleted successfully!"}
        missing = client.get(f"/api/notes/{note['id']}")

    assert missing.status_code == 404
    assert missing.json() == {"message": f"Not found Note with id {note['id']}"}


def test_missing_records_and_delete_all(tmp_path):
    with make_client(tmp_path) as client:
        assert client.put("/api/notes/999", json={"title": "Nope"}).status_code == 404
        assert client.delete("/api/notes/999").status_code == 404
        create_note(client, title="One")
        create_note(client, title="Two")

        response = client.delete("/api/notes")
        assert response.status_code == 200
        assert response.json() == {"message": "2 Notes were deleted successfully!"}
        assert client.get("/api/notes").json() == []
