import boto3
import os
from dotenv import load_dotenv

load_dotenv()

AWS_PROFILE = os.getenv("AWS_PROFILE")
AWS_REGION = os.getenv("AWS_REGION")
MAX_TEMPLATE_SIZE = 51200  # 50 KB in bytes

def get_aws_client(service_name: str):
    session = boto3.Session(
        profile_name=AWS_PROFILE,
        region_name=AWS_REGION
    )
    return session.client(service_name)


def validate_template_size(template_body: str) -> None:
    """Validate the maximum size of an inline CloudFormation template."""

    template_size = len(template_body.encode("utf-8"))

    if template_size > MAX_TEMPLATE_SIZE:
        raise ValueError(
            f"Template size is {template_size} bytes. "
            f"Maximum allowed size is {MAX_TEMPLATE_SIZE} bytes. "
            "Use an S3 TemplateURL for larger templates."
        )
