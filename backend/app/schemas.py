"""Pydantic schemas for API requests and responses."""

from datetime import datetime
from decimal import Decimal
from pydantic import BaseModel, ConfigDict, Field


class InvalidRowError(BaseModel):
    """Describes a single rejected CSV row and why it failed validation."""

    row_number: int
    transaction_id: str | None = None
    customer_name: str | None = None
    account_number: str | None = None
    amount: str | None = None
    reason: str


class TransactionOut(BaseModel):
    """Serialized transaction record."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    batch_id: int
    transaction_id: str
    customer_name: str
    account_number: str
    amount: Decimal
    status: str
    created_at: datetime


class BatchSummaryOut(BaseModel):
    """Batch overview with transaction status counts."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    filename: str
    uploaded_by: str
    status: str
    total_rows: int
    valid_count: int
    invalid_count: int
    pending_count: int
    authorized_count: int
    created_at: datetime
    approved_at: datetime | None = None
    approved_by: str | None = None


class BatchDetailOut(BatchSummaryOut):
    """Batch overview including all stored transactions."""

    transactions: list[TransactionOut]


class UploadResponse(BaseModel):
    """Response returned after processing a CSV upload."""

    message: str
    batch: BatchSummaryOut
    total_rows: int
    valid_count: int
    invalid_count: int
    invalid_rows: list[InvalidRowError]


class ApproveBatchRequest(BaseModel):
    """Optional payload when approving a batch."""

    approved_by: str = Field(default="Checker", min_length=1, max_length=100)


class ApproveBatchResponse(BaseModel):
    """Response returned after approving a batch."""

    message: str
    batch: BatchSummaryOut
    approved_transactions_count: int


class AuditLogOut(BaseModel):
    """Serialized audit log entry."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    batch_id: int | None = None
    action: str
    actor: str
    details: str
    created_at: datetime
