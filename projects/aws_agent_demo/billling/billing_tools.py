import os
from pathlib import Path
import boto3
import pandas as pd
from langchain_core.tools import tool
from dotenv import load_dotenv
import zipfile
import json
import hashlib

load_dotenv()

AWS_PROFILE = os.getenv("AWS_PROFILE")
AWS_REGION = os.getenv("AWS_REGION")
BUCKET_NAME = os.getenv("AWS_BILLING_BUCKET")
S3_PREFIX = os.getenv("AWS_BILLING_PREFIX")

# Validate configuration
if not all([AWS_PROFILE, AWS_REGION, BUCKET_NAME, S3_PREFIX]):
    raise ValueError("Missing AWS configuration in .env")

# AWS S3 configuration
session = boto3.Session(profile_name=AWS_PROFILE, region_name=AWS_REGION)
s3_client = session.client("s3")

# Current directory containing billing_tools.py
BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

# Create billing_data inside aws_agent_demo
BILLING_LOCAL_DIR = BASE_DIR.parent / "billing_data"

# Create directory if it doesn't exist
BILLING_LOCAL_DIR.mkdir(parents=True,exist_ok=True)

@tool
def list_billing_reports() -> str:
    """List available AWS billing ZIP reports from the configured S3 bucket."""
    try:
        paginator = s3_client.get_paginator("list_objects_v2")
        reports = []
        for page in paginator.paginate(Bucket = BUCKET_NAME, Prefix = S3_PREFIX):
            for obj in page.get("Contents", []):
                key = obj["Key"]
                if key.lower().endswith(".csv.zip"):
                    reports.append({
                        "s3_key": key,
                        "size_mb": round(
                            obj["Size"] / (1024 * 1024), 2
                        ),
                        "last_modified": obj["LastModified"].isoformat()
                    })
            if not reports:
                return "No billing reports found in S3."
            
            return json.dumps(reports, indent=2)

    except Exception as e:
        return f"Error listing billing reports: {str(e)}"

@tool
def download_billing_reports(s3_key: str)-> str:
    """Download an AWS billing CSV ZIP report from S3 and extract its CSV files locally."""
    try:
        # Validate S3 key
        if not s3_key.startswith(S3_PREFIX):
            return "Invalid S3 key: outside billing export prefix."

        if not s3_key.lower().endswith(".csv.zip"):
            return "Unsupported file format. Expected CSV ZIP."

        # Create report-specific directory
        report_hash = hashlib.sha256(s3_key.encode()).hexdigest()[:12]

        zip_path = BILLING_LOCAL_DIR / report_hash
        zip_path.mkdir(parents=True, exist_ok=True)

        # Extract original filename from S3 key
        zip_file_name = Path(s3_key).name
        zip_file_path = zip_path / zip_file_name

        # Download from S3
        s3_client.download_file(BUCKET_NAME, s3_key, str(zip_file_path))

        # Validate ZIP
        if not zipfile.is_zipfile(zip_file_path):
            return "Downloaded file is not a valid ZIP archive."

        # Extract CSV files
        with zipfile.ZipFile(zip_file_path, "r") as archive:
            # Prevent unsafe paths inside ZIP
            for name in archive.namelist():
                target = (zip_path / name).resolve()

                if not target.is_relative_to(zip_path.resolve()):
                    return f"Unsafe ZIP entry detected: {name}"
                
            archive.extractall(zip_path)

            csv_files = [str(zip_path / name) for name in archive.namelist() if name.lower().endswith(".csv")]

            if not csv_files:
                return "ZIP archive downloaded and extracted, but no CSV files were found."

        # Return extracted file information
        return json.dumps({
            "status": "success",
            "s3_key": s3_key,
            "download_directory": str(zip_path),
            "csv_files": csv_files
        }, indent=2)

    except Exception as e:
        return f"Error downloading billing report: {str(e)}"


@tool
def get_total_cost(csv_path: str) -> str:
    """
    Calculate total AWS billing cost using net unblended cost.
    Report tax separately and group results by currency.
    """

    try:
        # Validate CSV file
        file_path = Path(csv_path)

        if not file_path.exists():
            return f"Billing CSV file not found: {csv_path}"

        # Read billing data
        df = pd.read_csv(file_path, low_memory=False)

        # Validate required columns
        required_columns = [
            "line_item_line_item_type",
            "line_item_currency_code",
            "line_item_unblended_cost",
            "line_item_net_unblended_cost"
        ]

        missing_columns = [
            col for col in required_columns if col not in df.columns
        ]

        if missing_columns:
            return f"Missing required columns: {missing_columns}"

        # Convert cost columns to numeric
        df["line_item_net_unblended_cost"] = pd.to_numeric(
            df["line_item_net_unblended_cost"], errors="coerce"
        )

        df["line_item_unblended_cost"] = pd.to_numeric(
            df["line_item_unblended_cost"], errors="coerce"
        )

        # Use net cost where available.
        # Fall back to unblended cost where net cost is empty.
        df["calculated_cost"] = (
            df["line_item_net_unblended_cost"]
            .combine_first(df["line_item_unblended_cost"])
            .fillna(0)
        )

        fallback_count = int(
            df["line_item_net_unblended_cost"].isna().sum()
        )

        # Identify tax and non-tax records
        tax_mask = (
            df["line_item_line_item_type"]
            .fillna("")
            .str.strip()
            .str.lower() == "tax"
        )

        tax_df = df[tax_mask]
        usage_df = df[~tax_mask]

        # Group costs by currency
        usage_costs = (
            usage_df.groupby("line_item_currency_code")["calculated_cost"]
            .sum()
        )

        tax_costs = (
            tax_df.groupby("line_item_currency_code")["calculated_cost"]
            .sum()
        )

        # Combine currencies without mixing them
        currencies = sorted(
            set(usage_costs.index) | set(tax_costs.index)
        )

        results = []

        for currency in currencies:

            usage_cost = float(usage_costs.get(currency, 0))
            tax_cost = float(tax_costs.get(currency, 0))

            results.append({
                "currency": currency,
                "net_cost_before_tax": round(usage_cost, 4),
                "tax": round(tax_cost, 4),
                "total_including_tax": round(
                    usage_cost + tax_cost, 4
                )
            })

        # Billing period information
        billing_period = {}

        for col in [
            "bill_billing_period_start_date",
            "bill_billing_period_end_date"
        ]:
            if col in df.columns and not df[col].dropna().empty:
                billing_period[col] = str(df[col].dropna().iloc[0])

        return json.dumps({
            "status": "success",
            "billing_period": billing_period,
            "cost_metric": "Net unblended cost",
            "tax_treatment": "Reported separately",
            "net_cost_fallback_rows": fallback_count,
            "currency_wise_summary": results
        }, indent=2)

    except Exception as e:
        return f"Error calculating total AWS cost: {str(e)}"


@tool
def get_service_cost(csv_path: str, service_name: str = "") -> str:
    """
    Calculate AWS cost by service using net unblended cost.
    If service_name is provided, return that service's cost.
    Otherwise, return costs for all services sorted by cost.
    Tax is reported separately.
    """

    try:
        # Validate CSV file
        file_path = Path(csv_path)

        if not file_path.exists():
            return f"Billing CSV file not found: {csv_path}"

        # Read billing data
        df = pd.read_csv(file_path, low_memory=False)

        # Validate required columns
        required_columns = [
            "line_item_product_code",
            "line_item_line_item_type",
            "line_item_currency_code",
            "line_item_net_unblended_cost",
            "line_item_unblended_cost"
        ]

        missing_columns = [
            col for col in required_columns if col not in df.columns
        ]

        if missing_columns:
            return f"Missing required columns: {missing_columns}"

        # Convert cost columns to numeric
        df["line_item_net_unblended_cost"] = pd.to_numeric(
            df["line_item_net_unblended_cost"], errors="coerce"
        )

        df["line_item_unblended_cost"] = pd.to_numeric(
            df["line_item_unblended_cost"], errors="coerce"
        )

        # Calculate cost using net cost, fallback to unblended cost
        df["calculated_cost"] = (
            df["line_item_net_unblended_cost"]
            .combine_first(df["line_item_unblended_cost"])
            .fillna(0)
        )

        # Identify tax records
        tax_mask = (
            df["line_item_line_item_type"]
            .fillna("")
            .str.strip()
            .str.lower() == "tax"
        )

        # Separate tax and non-tax records
        tax_df = df[tax_mask]
        service_df = df[~tax_mask].copy()

        # Exclude rows without a service identifier
        service_df = service_df[
            service_df["line_item_product_code"].notna()
            & (service_df["line_item_product_code"].astype(str).str.strip() != "")
        ]

        # Filter requested service, if provided
        if service_name:
            service_df = service_df[
                service_df["line_item_product_code"].str.contains(
                    service_name, case=False, na=False, regex=False
                )
            ]

            tax_df = tax_df[
                tax_df["line_item_product_code"].str.contains(
                    service_name, case=False, na=False, regex=False
                )
            ]

        # Group service costs by service and currency
        service_costs = (
            service_df.groupby(
                ["line_item_product_code", "line_item_currency_code"],
                dropna=False
            )["calculated_cost"]
            .sum()
            .reset_index()
        )

        # Group tax separately by currency
        tax_costs = (
            tax_df.groupby("line_item_currency_code")["calculated_cost"]
            .sum()
            .to_dict()
        )

        # Prepare response
        results = []

        for _, row in service_costs.iterrows():

            service = row["line_item_product_code"]
            currency = row["line_item_currency_code"]

            service_tax = tax_costs.get(currency, 0)

            results.append({
                "service": service,
                "currency": currency,
                "net_cost_before_tax": round(
                    float(row["calculated_cost"]), 4
                ),
                "tax_for_currency": round(float(service_tax), 4)
            })

        # Sort by service cost, descending
        results.sort(
            key=lambda x: x["net_cost_before_tax"],
            reverse=True
        )

        return json.dumps({
            "status": "success",
            "service_filter": service_name or "All services",
            "cost_metric": "Net unblended cost",
            "tax_treatment": "Reported separately by currency",
            "services": results
        }, indent=2)

    except Exception as e:
        return f"Error calculating service cost: {str(e)}"
