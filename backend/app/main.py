"""FastAPI application entry point and REST API endpoints."""

from contextlib import asynccontextmanager
from fastapi import Body, Depends, FastAPI, File, Form, HTTPException, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import case, func, select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, selectinload

from app.config import get_settings
from app.database import Base, engine, get_db
from app.models import AuditLog, Batch, Transaction, utc_now
from app.schemas import (
    ApproveBatchRequest,
    ApproveBatchResponse,
    AuditLogOut,
    BatchDetailOut,
    BatchSummaryOut,
    TransactionOut,
    UploadResponse,
)
from app.services.csv_importer import CSVFormatError, parse_and_validate_csv

settings = get_settings()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Initialize database tables on startup."""
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title=settings.app_title,
    version=settings.app_version,
    description=(
        "Maker-Checker transaction CSV import and batch approval REST API "
        "built with FastAPI and PostgreSQL."
    ),
    lifespan=lifespan,
)

allow_origin_regex = (
    None if "*" in settings.cors_origins else r"^https://.*\.(vercel|netlify)\.app$"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_origin_regex=allow_origin_regex,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _build_batch_summary(
    batch: Batch, pending_count: int, authorized_count: int
) -> BatchSummaryOut:
    """Convert a Batch ORM object and status counts into BatchSummaryOut."""
    return BatchSummaryOut(
        id=batch.id,
        filename=batch.filename,
        uploaded_by=batch.uploaded_by,
        status=batch.status,
        total_rows=batch.total_rows,
        valid_count=batch.valid_count,
        invalid_count=batch.invalid_count,
        pending_count=pending_count,
        authorized_count=authorized_count,
        created_at=batch.created_at,
        approved_at=batch.approved_at,
        approved_by=batch.approved_by,
    )


@app.get("/", tags=["Health"])
def root() -> dict[str, str]:
    """Basic API info and Swagger docs pointer."""
    return {
        "service": settings.app_title,
        "version": settings.app_version,
        "docs": "/docs",
    }


@app.get("/health", tags=["Health"])
def health_check(db: Session = Depends(get_db)) -> dict[str, str]:
    """Verify API and database connectivity."""
    try:
        db.execute(text("SELECT 1"))
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database connection failed",
        ) from exc

    db_backend = "sqlite" if settings.database_url.startswith("sqlite") else "postgresql"
    return {"status": "ok", "database": db_backend}


@app.post(
    "/upload",
    response_model=UploadResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Batches"],
    summary="Upload and validate a transaction CSV file",
)
async def upload_csv(
    file: UploadFile = File(..., description="CSV file with transaction_id, customer_name, account_number, amount"),
    uploaded_by: str = Form("Maker", description="Maker name or identifier"),
    db: Session = Depends(get_db),
):
    """Validate uploaded CSV rows, store valid PENDING transactions in a Batch, and log the action."""
    filename = (file.filename or "upload.csv").strip() or "upload.csv"
    if not filename.lower().endswith(".csv"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only .csv files are supported.",
        )

    raw_bytes = await file.read()
    try:
        parse_result = parse_and_validate_csv(raw_bytes, db)
    except CSVFormatError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    if parse_result.total_rows == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="CSV file contains headers but no data rows.",
        )

    if not parse_result.valid_rows:
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={
                "detail": "No valid transactions found in CSV.",
                "total_rows": parse_result.total_rows,
                "valid_count": 0,
                "invalid_count": len(parse_result.invalid_rows),
                "invalid_rows": [row.model_dump() for row in parse_result.invalid_rows],
            },
        )

    maker_name = uploaded_by.strip() or "Maker"
    batch = Batch(
        filename=filename,
        uploaded_by=maker_name,
        status="PENDING",
        total_rows=parse_result.total_rows,
        valid_count=len(parse_result.valid_rows),
        invalid_count=len(parse_result.invalid_rows),
    )
    db.add(batch)
    db.flush()

    transactions = [
        Transaction(
            batch_id=batch.id,
            transaction_id=row.transaction_id,
            customer_name=row.customer_name,
            account_number=row.account_number,
            amount=row.amount,
            status="PENDING",
        )
        for row in parse_result.valid_rows
    ]
    db.add_all(transactions)

    audit_entry = AuditLog(
        batch_id=batch.id,
        action="BATCH_UPLOADED",
        actor=maker_name,
        details=(
            f"Uploaded '{filename}' (Batch #{batch.id}): "
            f"{len(parse_result.valid_rows)} valid PENDING, "
            f"{len(parse_result.invalid_rows)} invalid out of {parse_result.total_rows} row(s)."
        ),
    )
    db.add(audit_entry)

    try:
        db.commit()
        db.refresh(batch)
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to save uploaded batch to database.",
        ) from exc

    summary = _build_batch_summary(
        batch=batch,
        pending_count=len(parse_result.valid_rows),
        authorized_count=0,
    )
    return UploadResponse(
        message=(
            f"Batch #{batch.id} created with {batch.valid_count} PENDING transaction(s)"
            + (f" and {batch.invalid_count} rejected row(s)." if batch.invalid_count else ".")
        ),
        batch=summary,
        total_rows=parse_result.total_rows,
        valid_count=batch.valid_count,
        invalid_count=batch.invalid_count,
        invalid_rows=parse_result.invalid_rows,
    )


@app.get(
    "/batches",
    response_model=list[BatchSummaryOut],
    tags=["Batches"],
    summary="List all uploaded batches with transaction counts",
)
def list_batches(db: Session = Depends(get_db)) -> list[BatchSummaryOut]:
    """Return all uploaded batches ordered newest-first with PENDING and AUTHORIZED counts."""
    pending_expr = func.coalesce(
        func.sum(case((Transaction.status == "PENDING", 1), else_=0)), 0
    )
    authorized_expr = func.coalesce(
        func.sum(case((Transaction.status == "AUTHORIZED", 1), else_=0)), 0
    )

    stmt = (
        select(
            Batch,
            pending_expr.label("pending_count"),
            authorized_expr.label("authorized_count"),
        )
        .outerjoin(Transaction, Transaction.batch_id == Batch.id)
        .group_by(Batch.id)
        .order_by(Batch.created_at.desc(), Batch.id.desc())
    )
    rows = db.execute(stmt).all()
    return [
        _build_batch_summary(batch, int(pending_count), int(authorized_count))
        for batch, pending_count, authorized_count in rows
    ]


@app.get(
    "/batches/{batch_id}",
    response_model=BatchDetailOut,
    tags=["Batches"],
    summary="Get batch details and its transactions",
)
def get_batch_detail(batch_id: int, db: Session = Depends(get_db)) -> BatchDetailOut:
    """Return a single batch and all its stored transactions."""
    batch = db.scalar(
        select(Batch)
        .options(selectinload(Batch.transactions))
        .where(Batch.id == batch_id)
    )
    if not batch:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Batch #{batch_id} not found.",
        )

    pending_count = sum(1 for tx in batch.transactions if tx.status == "PENDING")
    authorized_count = sum(1 for tx in batch.transactions if tx.status == "AUTHORIZED")

    return BatchDetailOut(
        id=batch.id,
        filename=batch.filename,
        uploaded_by=batch.uploaded_by,
        status=batch.status,
        total_rows=batch.total_rows,
        valid_count=batch.valid_count,
        invalid_count=batch.invalid_count,
        pending_count=pending_count,
        authorized_count=authorized_count,
        created_at=batch.created_at,
        approved_at=batch.approved_at,
        approved_by=batch.approved_by,
        transactions=[TransactionOut.model_validate(tx) for tx in batch.transactions],
    )


@app.post(
    "/batches/{batch_id}/approve",
    response_model=ApproveBatchResponse,
    tags=["Batches"],
    summary="Approve a batch and authorize all pending transactions",
)
def approve_batch(
    batch_id: int,
    payload: ApproveBatchRequest | None = Body(default=None),
    db: Session = Depends(get_db),
) -> ApproveBatchResponse:
    """Change all PENDING transactions in the batch to AUTHORIZED and record an audit log."""
    batch = db.scalar(
        select(Batch)
        .options(selectinload(Batch.transactions))
        .where(Batch.id == batch_id)
    )
    if not batch:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Batch #{batch_id} not found.",
        )

    pending_txs = [tx for tx in batch.transactions if tx.status == "PENDING"]
    if batch.status == "AUTHORIZED" or not pending_txs:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Batch #{batch_id} is already authorized or has no pending transactions.",
        )

    checker_name = payload.approved_by.strip() if payload else "Checker"
    for tx in pending_txs:
        tx.status = "AUTHORIZED"

    batch.status = "AUTHORIZED"
    batch.approved_at = utc_now()
    batch.approved_by = checker_name

    approved_count = len(pending_txs)
    audit_entry = AuditLog(
        batch_id=batch.id,
        action="BATCH_APPROVED",
        actor=checker_name,
        details=(
            f"Approved Batch #{batch.id} ('{batch.filename}'): "
            f"{approved_count} transaction(s) changed from PENDING to AUTHORIZED."
        ),
    )
    db.add(audit_entry)

    try:
        db.commit()
        db.refresh(batch)
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to approve batch.",
        ) from exc

    authorized_count = sum(1 for tx in batch.transactions if tx.status == "AUTHORIZED")
    return ApproveBatchResponse(
        message=f"Batch #{batch.id} approved. {approved_count} transaction(s) authorized.",
        batch=_build_batch_summary(batch, pending_count=0, authorized_count=authorized_count),
        approved_transactions_count=approved_count,
    )


@app.get(
    "/audit-logs",
    response_model=list[AuditLogOut],
    tags=["Audit Logs"],
    summary="List upload and approval audit logs",
)
def list_audit_logs(db: Session = Depends(get_db)) -> list[AuditLogOut]:
    """Return audit log entries ordered newest-first."""
    logs = db.scalars(
        select(AuditLog).order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
    ).all()
    return [AuditLogOut.model_validate(entry) for entry in logs]
