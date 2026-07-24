import json
import os
from typing import Any, Optional

from dotenv import load_dotenv
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google.oauth2.service_account import Credentials as ServiceAccountCredentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

load_dotenv()

SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]

SHEET_ID = os.getenv("GOOGLE_SHEET_ID", "")
SERVICE_ACCOUNT_FILE = os.getenv("GOOGLE_SERVICE_ACCOUNT_FILE", "")
TOKEN_FILE = os.getenv("GOOGLE_TOKEN_FILE", "token.json")
CREDENTIALS_JSON = os.getenv("GOOGLE_CREDENTIALS_JSON", "")


def _get_credentials() -> Credentials:
    if SERVICE_ACCOUNT_FILE:
        return ServiceAccountCredentials.from_service_account_file(
            SERVICE_ACCOUNT_FILE, scopes=SCOPES
        )
    if CREDENTIALS_JSON:
        creds_dict = json.loads(CREDENTIALS_JSON)
        return ServiceAccountCredentials.from_service_account_info(
            creds_dict, scopes=SCOPES
        )
    creds = None
    if os.path.exists(TOKEN_FILE):
        creds = Credentials.from_authorized_user_file(TOKEN_FILE, SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            raise RuntimeError(
                "No valid Google credentials found. Set GOOGLE_SERVICE_ACCOUNT_FILE "
                "or GOOGLE_CREDENTIALS_JSON, or run OAuth flow."
            )
    return creds


def _get_service():
    creds = _get_credentials()
    return build("sheets", "v4", credentials=creds)


async def read_sheet(
    sheet_name: str,
    range_: str = "A:Z",
    spreadsheet_id: Optional[str] = None,
) -> list[list[Any]]:
    sid = spreadsheet_id or SHEET_ID
    if not sid:
        raise ValueError("GOOGLE_SHEET_ID is not configured")
    try:
        service = _get_service()
        result = (
            service.spreadsheets()
            .values()
            .get(spreadsheetId=sid, range=f"{sheet_name}!{range_}")
            .execute()
        )
        return result.get("values", [])
    except HttpError as e:
        raise RuntimeError(f"Google Sheets API error: {e}")


async def append_row(
    sheet_name: str,
    values: list[Any],
    spreadsheet_id: Optional[str] = None,
) -> int:
    sid = spreadsheet_id or SHEET_ID
    if not sid:
        raise ValueError("GOOGLE_SHEET_ID is not configured")
    try:
        service = _get_service()
        body = {"values": [values]}
        result = (
            service.spreadsheets()
            .values()
            .append(
                spreadsheetId=sid,
                range=f"{sheet_name}!A:A",
                valueInputOption="USER_ENTERED",
                insertDataOption="INSERT_ROWS",
                body=body,
            )
            .execute()
        )
        return result.get("updates", {}).get("updatedRows", 0)
    except HttpError as e:
        raise RuntimeError(f"Google Sheets API error: {e}")


async def update_row(
    sheet_name: str,
    row_number: int,
    values: list[Any],
    spreadsheet_id: Optional[str] = None,
) -> int:
    sid = spreadsheet_id or SHEET_ID
    if not sid:
        raise ValueError("GOOGLE_SHEET_ID is not configured")
    try:
        service = _get_service()
        range_str = f"{sheet_name}!A{row_number}"
        body = {"values": [values]}
        result = (
            service.spreadsheets()
            .values()
            .update(
                spreadsheetId=sid,
                range=range_str,
                valueInputOption="USER_ENTERED",
                body=body,
            )
            .execute()
        )
        return result.get("updatedRows", 0)
    except HttpError as e:
        raise RuntimeError(f"Google Sheets API error: {e}")


async def batch_update(
    sheet_name: str,
    rows: list[dict[str, Any]],
    spreadsheet_id: Optional[str] = None,
) -> int:
    sid = spreadsheet_id or SHEET_ID
    if not sid:
        raise ValueError("GOOGLE_SHEET_ID is not configured")
    try:
        service = _get_service()
        body = {"valueInputOption": "USER_ENTERED", "data": []}
        for row in rows:
            body["data"].append(
                {
                    "range": f"{sheet_name}!A{row['row']}",
                    "values": [row["values"]],
                }
            )
        result = (
            service.spreadsheets()
            .values()
            .batchUpdate(spreadsheetId=sid, body=body)
            .execute()
        )
        return result.get("totalUpdatedRows", 0)
    except HttpError as e:
        raise RuntimeError(f"Google Sheets API error: {e}")
