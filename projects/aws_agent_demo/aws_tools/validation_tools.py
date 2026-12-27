from botocore.exceptions import ClientError, BotoCoreError
from langchain_core.tools import tool
from aws_tools.aws_session import get_aws_client, validate_template_size

@tool
def validate_cft_template(template_body: str) -> str:
    """Validate a CloudFormation template using AWS CloudFormation.
        Args:
            template_body: Complete CloudFormation YAML or JSON template content.
        Returns:
            Validation result and template metadata."""
    try:
        if not template_body or not template_body.strip():
            return "Validation failed: Template content is empty."

        template_size = len(template_body.encode("utf-8"))

        # Check template size
        validate_template_size(template_body)
        
        # Create CloudFormation client
        cft_client = get_aws_client("cloudformation")

        # Call AWS CloudFormation validation API
        response = cft_client.validate_template(TemplateBody=template_body)

        # Extract validation metadata
        description = response.get("Description", "No description")
        parameters = response.get("Parameters", [])
        capabilities = response.get("Capabilities", [])
        transforms = response.get("DeclaredTransforms", [])

        result = [
            "CloudFormation template validation successful!",
            f"Description: {description}",
            f"Parameters: {len(parameters)}",
            f"Capabilities: {capabilities}",
            f"Transforms: {transforms}"
        ]
        return "\n".join(result)

    except ValueError as e:
        return f"Template validation error: {str(e)}"

    except ClientError as e:
        error_msg = e.response["Error"].get("Message",str(e))
        return f"CFT Validation failed:{error_msg}"

    except BotoCoreError as e:
        return f"AWS SDK error: {str(e)}"

    except Exception as e:
        return f"Unexpected validation error: {str(e)}"