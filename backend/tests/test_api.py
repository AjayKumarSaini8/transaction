"""Unit and integration tests for the Transaction Import & Approval API."""

from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.config import normalize_database_url, parse_cors_origins
from app.database import Base, get_db
from app.main import app


@pytest.fixture()
def client(tmp_path: Path):
    """Provide a TestClient backed by an isolated temporary database per test."""
    db_path = tmp_path / "test.db"
    test_engine = create_engine(
        f"sqlite:///{db_path}",
        connect_args={"check_same_thread": False},
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)
    Base.metadata.create_all(bind=test_engine)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    test_engine.dispose()


def _upload_csv(client: TestClient, csv_content: str, filename: str = "tx.csv", uploaded_by: str = "Alice"):
    return client.post(
        "/upload",
        files={"file": (filename, csv_content.encode("utf-8"), "text/csv")},
        data={"uploaded_by": uploaded_by},
    )


def test_normalize_database_url():
    assert normalize_database_url(None) == "sqlite:///./local_dev.db"
    assert (
        normalize_database_url("postgres://user:pass@host:5432/db")
        == "postgresql+psycopg://user:pass@host:5432/db"
    )
    assert (
        normalize_database_url("postgresql://user:pass@host:5432/db?sslmode=require")
        == "postgresql+psycopg://user:pass@host:5432/db?sslmode=require"
    )


def test_cors_origins_and_vercel_regex(client: TestClient):
    assert parse_cors_origins("https://demo.vercel.app/, http://localhost:5173/") == [
        "https://demo.vercel.app",
        "http://localhost:5173",
    ]
    assert parse_cors_origins("*") == ["*"]

    preflight = client.options(
        "/upload",
        headers={
            "Origin": "https://transaction-frontend.vercel.app",
            "Access-Control-Request-Method": "POST",
        },
    )
    assert preflight.status_code == 200
    assert (
        preflight.headers.get("access-control-allow-origin")
        == "https://transaction-frontend.vercel.app"
    )


def test_upload_valid_and_invalid_rows_and_approve_flow(client: TestClient):
    csv_data = (
        "transaction_id, customer_name, account_number, amount\n"
        "TXN-1001, John Doe, ACC-001, 250.50\n"
        "TXN-1002, Jane Smith, ACC-002, 100\n"
        ", Missing ID, ACC-003, 50\n"
        "TXN-1004, Zero Amount, ACC-004, 0\n"
        "TXN-1005, Negative Amount, ACC-005, -25.00\n"
        "TXN-1006, Bad Amount, ACC-006, abc\n"
        "TXN-1001, Duplicate In CSV, ACC-007, 99.00\n"
    )

    resp = _upload_csv(client, csv_data, filename="mixed.csv", uploaded_by="Maker1")
    assert resp.status_code == 201
    body = resp.json()

    assert body["total_rows"] == 7
    assert body["valid_count"] == 2
    assert body["invalid_count"] == 5
    assert body["batch"]["status"] == "PENDING"
    assert body["batch"]["pending_count"] == 2
    assert body["batch"]["authorized_count"] == 0
    assert body["batch"]["uploaded_by"] == "Maker1"

    reasons = {row["row_number"]: row["reason"] for row in body["invalid_rows"]}
    assert "Missing mandatory field(s): transaction_id" in reasons[4]
    assert "greater than zero" in reasons[5]
    assert "greater than zero" in reasons[6]
    assert "not a valid number" in reasons[7]
    assert "Duplicate transaction_id 'TXN-1001' within CSV file" in reasons[8]

    batch_id = body["batch"]["id"]

    # Check GET /batches
    batches_resp = client.get("/batches")
    assert batches_resp.status_code == 200
    batches = batches_resp.json()
    assert len(batches) == 1
    assert batches[0]["id"] == batch_id
    assert batches[0]["pending_count"] == 2

    # Check GET /batches/{id}
    detail_resp = client.get(f"/batches/{batch_id}")
    assert detail_resp.status_code == 200
    detail = detail_resp.json()
    assert len(detail["transactions"]) == 2
    assert all(tx["status"] == "PENDING" for tx in detail["transactions"])

    # Approve batch
    approve_resp = client.post(
        f"/batches/{batch_id}/approve",
        json={"approved_by": "Checker1"},
    )
    assert approve_resp.status_code == 200
    approved = approve_resp.json()
    assert approved["approved_transactions_count"] == 2
    assert approved["batch"]["status"] == "AUTHORIZED"
    assert approved["batch"]["pending_count"] == 0
    assert approved["batch"]["authorized_count"] == 2
    assert approved["batch"]["approved_by"] == "Checker1"

    # Re-approving an already authorized batch should fail with 400
    reapprove_resp = client.post(f"/batches/{batch_id}/approve")
    assert reapprove_resp.status_code == 400

    # Verify audit logs recorded both upload and approval
    logs_resp = client.get("/audit-logs")
    assert logs_resp.status_code == 200
    logs = logs_resp.json()
    assert len(logs) == 2
    actions = {log["action"] for log in logs}
    assert actions == {"BATCH_UPLOADED", "BATCH_APPROVED"}


def test_duplicate_transaction_id_across_uploads_is_rejected(client: TestClient):
    first_csv = (
        "transaction_id,customer_name,account_number,amount\n"
        "TXN-2001,Alice,ACC-10,150.00\n"
    )
    second_csv = (
        "transaction_id,customer_name,account_number,amount\n"
        "TXN-2001,Alice Duplicate,ACC-10,150.00\n"
    )

    resp1 = _upload_csv(client, first_csv, filename="first.csv")
    assert resp1.status_code == 201

    resp2 = _upload_csv(client, second_csv, filename="second.csv")
    assert resp2.status_code == 400
    body2 = resp2.json()
    assert body2["valid_count"] == 0
    assert body2["invalid_count"] == 1
    assert "already exists in database" in body2["invalid_rows"][0]["reason"]


def test_invalid_file_extension_and_missing_headers(client: TestClient):
    bad_ext = client.post(
        "/upload",
        files={"file": ("data.txt", b"a,b,c\n1,2,3\n", "text/plain")},
    )
    assert bad_ext.status_code == 400

    missing_hdr = _upload_csv(client, "transaction_id,customer_name\nTX1,Bob\n")
    assert missing_hdr.status_code == 400
    assert "Missing required CSV column" in missing_hdr.json()["detail"]


def test_batch_not_found(client: TestClient):
    assert client.get("/batches/999").status_code == 404
    assert client.post("/batches/999/approve").status_code == 404


def test_sample_transactions_csv_workflow(client: TestClient):
    sample_csv_path = Path(__file__).resolve().parents[2] / "sample_transactions.csv"
    csv_bytes = sample_csv_path.read_bytes()

    upload_resp = client.post(
        "/upload",
        files={"file": ("sample_transactions.csv", csv_bytes, "text/csv")},
        data={"uploaded_by": "Maker"},
    )
    assert upload_resp.status_code == 201
    data = upload_resp.json()
    assert data["total_rows"] == 8
    assert data["valid_count"] == 5
    assert data["invalid_count"] == 3
    assert data["batch"]["status"] == "PENDING"

