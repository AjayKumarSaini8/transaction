"""CSV parsing and row-level validation service for transaction imports."""

import csv
import io
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Transaction
from app.schemas import InvalidRowError

REQUIRED_COLUMNS = ("transaction_id", "customer_name", "account_number", "amount")


class CSVFormatError(ValueError):
    """Raised when the uploaded CSV file cannot be parsed or lacks required headers."""


@dataclass
class ValidatedTransactionRow:
    """Validated row ready for database insertion."""

    transaction_id: str
    customer_name: str
    account_number: str
    amount: Decimal


@dataclass
class CSVParseResult:
    """Result of parsing and validating an uploaded CSV file."""

    total_rows: int
    valid_rows: list[ValidatedTransactionRow]
    invalid_rows: list[InvalidRowError]


def _decode_csv_bytes(raw_bytes: bytes) -> str:
    """Decode uploaded CSV bytes as UTF-8 (supporting optional BOM)."""
    if not raw_bytes or not raw_bytes.strip():
        raise CSVFormatError("Uploaded CSV file is empty.")
    try:
        return raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise CSVFormatError("CSV file must be UTF-8 encoded.") from exc


def _parse_positive_amount(raw_amount: str) -> tuple[Decimal | None, str | None]:
    """Parse amount as Decimal and verify it is finite and strictly positive."""
    try:
        parsed = Decimal(raw_amount)
    except InvalidOperation:
        return None, f"amount '{raw_amount}' is not a valid number"

    if not parsed.is_finite():
        return None, "amount must be a finite number"
    if parsed <= 0:
        return None, "amount must be greater than zero"

    rounded = parsed.quantize(Decimal("0.01"))
    if rounded <= 0:
        return None, "amount must be at least 0.01"
    return rounded, None


def parse_and_validate_csv(raw_bytes: bytes, db: Session) -> CSVParseResult:
    """Parse CSV bytes and validate mandatory fields, amount, and transaction_id uniqueness."""
    text = _decode_csv_bytes(raw_bytes)
    reader = csv.reader(io.StringIO(text))

    try:
        raw_headers = next(reader)
    except StopIteration as exc:
        raise CSVFormatError("Uploaded CSV file is empty.") from exc

    headers = [h.strip().lower() for h in raw_headers]
    missing_columns = [col for col in REQUIRED_COLUMNS if col not in headers]
    if missing_columns:
        raise CSVFormatError(
            f"Missing required CSV column(s): {', '.join(missing_columns)}. "
            f"Expected: {', '.join(REQUIRED_COLUMNS)}"
        )

    col_index = {col: headers.index(col) for col in REQUIRED_COLUMNS}
    raw_records: list[tuple[int, dict[str, str]]] = []
    candidate_ids: set[str] = set()

    for row_number, raw_row in enumerate(reader, start=2):
        # Skip completely blank lines
        if not raw_row or (len(raw_row) == 1 and not raw_row[0].strip()):
            continue

        record = {
            col: (raw_row[idx].strip() if idx < len(raw_row) else "")
            for col, idx in col_index.items()
        }
        raw_records.append((row_number, record))
        if record["transaction_id"]:
            candidate_ids.add(record["transaction_id"])

    existing_ids: set[str] = set()
    if candidate_ids:
        existing_ids = set(
            db.scalars(
                select(Transaction.transaction_id).where(
                    Transaction.transaction_id.in_(candidate_ids)
                )
            ).all()
        )

    seen_in_csv: set[str] = set()
    valid_rows: list[ValidatedTransactionRow] = []
    invalid_rows: list[InvalidRowError] = []

    for row_number, record in raw_records:
        errors: list[str] = []
        tx_id = record["transaction_id"]
        customer_name = record["customer_name"]
        account_number = record["account_number"]
        raw_amount = record["amount"]

        missing_fields = [field for field in REQUIRED_COLUMNS if not record[field]]
        if missing_fields:
            errors.append(f"Missing mandatory field(s): {', '.join(missing_fields)}")

        if tx_id:
            if tx_id in seen_in_csv:
                errors.append(f"Duplicate transaction_id '{tx_id}' within CSV file")
            elif tx_id in existing_ids:
                errors.append(f"transaction_id '{tx_id}' already exists in database")
            seen_in_csv.add(tx_id)

        parsed_amount: Decimal | None = None
        if raw_amount:
            parsed_amount, amount_err = _parse_positive_amount(raw_amount)
            if amount_err:
                errors.append(amount_err)

        if errors:
            invalid_rows.append(
                InvalidRowError(
                    row_number=row_number,
                    transaction_id=tx_id or None,
                    customer_name=customer_name or None,
                    account_number=account_number or None,
                    amount=raw_amount or None,
                    reason="; ".join(errors),
                )
            )
        else:
            valid_rows.append(
                ValidatedTransactionRow(
                    transaction_id=tx_id,
                    customer_name=customer_name,
                    account_number=account_number,
                    amount=parsed_amount,  # type: ignore[arg-type]
                )
            )

    return CSVParseResult(
        total_rows=len(raw_records),
        valid_rows=valid_rows,
        invalid_rows=invalid_rows,
    )
