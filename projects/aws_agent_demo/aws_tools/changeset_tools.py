"""
Its main responsibilities will be:
1. Accept a stack name and template content.
2. Determine whether this is a new stack or an update.
3. Create a CloudFormation change set.
4. Return the change set ID or ARN.
5. Allow the agent to retrieve the proposed changes for user review.
6. Need human approval

- create_cft_change_set() creates a proposed infrastructure change.
- describe_cft_change_set() retrieves information about the proposed change.
- execute_cft_change_set()  execute after explicit approval.
- describe_cft_stack()  monitor deployment status.
"""
from botocore.exceptions import ClientError, BotoCoreError
from langchain_core.tools import tool
import uuid, json
from aws_tools.aws_session import get_aws_client, validate_template_size
from aws_tools.template_tools import read_cft_template

@tool
def create_cft_change_set (
    stack_name: str,
    template_name: str,
    change_set_type: str,
    parameters: dict[str,str] | None = None,
    capabilities: list[str] | None = None
) ->str:
        """
    Create an AWS CloudFormation change set.

    Args:
        stack_name: Name of the CloudFormation stack.
        template_name: YAML or JSON template filename inside cloudformation folder.
        change_set_type: CREATE for a new stack or UPDATE for an existing stack.
        parameters: Optional CloudFormation parameter names and values.
        capabilities: Optional IAM capabilities required by the template.

    Returns:
        Change set creation result and its ARN.
    """
        try:
            # Validate input
            if not stack_name or not stack_name.strip():
                return "Error: Stack name cannot be empty."

            if not template_name or not template_name.strip():
                return "Error: Template name cannot be empty."
             
            change_set_type = change_set_type.upper()
            if change_set_type not in ['CREATE', 'UPDATE']:
                return "Error: change_set_type must be CREATE or UPDATE."

            # Read CloudFormation template
            template_body = read_cft_template.invoke({"template_name":template_name})

            if not isinstance(template_body,str) or not template_body.strip():
                return "Error: Unable to read CloudFormation template."
                 
            # Check template size
            validate_template_size(template_body)

            # Create CloudFormation client
            cft_client = get_aws_client("cloudformation")

            # Generate unique change set name
            change_set_name = f"aws-agent-changeset-{uuid.uuid4().hex[:8]}"

            # Prepare AWS API request
            request = {
            "StackName": stack_name,
            "TemplateBody": template_body,
            "ChangeSetName": change_set_name,
            "ChangeSetType": change_set_type
            }

            # Add optional parameters
            if parameters:
                request['Parameters']=[
                    {
                        "ParameterKey": key,
                        "ParameterValue":str(value)
                    }
                    for key, value in parameters.items()
                ]

            # Add optional capabilities
            if capabilities:
                request["Capabilities"] = capabilities

            # Submit change set creation request
            responce = cft_client.create_change_set(**request)

            change_set_id = responce["Id"]

            return (
                "CloudFormation change set creation submitted successfully.\n"
                f"Stack Name: {stack_name}\n"
                f"Template: {template_name}\n"
                f"Change Set Name: {change_set_name}\n"
                f"Change Set ID: {change_set_id}\n"
                f"Change Set Type: {change_set_type}\n"
                "Status: Creation in progress."
                )

        except ValueError as e:
            return f"Template validation error: {str(e)}"

        except ClientError as e:
            error = e.response.get("Error", {})
            return (
                f"AWS CloudFormation error: "
                f"{error.get('Code', 'Unknown')} - "
                f"{error.get('Message', str(e))}"
                )

        except BotoCoreError as e:
            return f"AWS SDK error: {str(e)}"

        except Exception as e:
            return f"Unexpected error: {str(e)}"

@tool
def describe_cft_change_set(stack_name:str,change_set_name: str) -> str:
    """Describe an AWS CloudFormation change set.This tool will call the AWS CloudFormation DescribeChangeSet API
    and retrieve the proposed infrastructure changes.
    Args:
        stack_name: Name of the CloudFormation stack.
        change_set_name: Change set name or ARN returned during creation.
    Returns:
        Change set status and proposed resource changes."""
    try:
    
        # Validate inputs
        if not stack_name or not stack_name.strip():
            return "Error: Stack name cannot be empty."

        if not change_set_name or not change_set_name.strip():
            return "Error: Change set name cannot be empty."

        # Create CloudFormation client
        cft_client = get_aws_client("cloudformation")

        # Call AWS DescribeChangeSet API
        response = cft_client.describe_change_set(StackName=stack_name, ChangeSetName=change_set_name)

        # Extract change set information
        change_set_status = response.get("Status", "UNKNOWN")
        execution_status = response.get("ExecutionStatus", "UNKNOWN")
        status_reason = response.get("StatusReason", "No status reason available")

        # Extract proposed resource changes
        resource_changes = []
        for change in response.get("Changes",[]):
            resource_change = change.get("ResourceChange",{})
            resource_changes.append({
            "Action": resource_change.get("Action", "UNKNOWN"),
            "LogicalResourceId": resource_change.get("LogicalResourceId", "UNKNOWN"),
            "PhysicalResourceId": resource_change.get("PhysicalResourceId", "Not yet created"),
            "ResourceType": resource_change.get("ResourceType", "UNKNOWN"),
            "Replacement": resource_change.get("Replacement", "UNKNOWN"),
            "Scope": resource_change.get("Scope", []),
            "Details": resource_change.get("Details", []),
            "BeforeContext": resource_change.get("BeforeContext", None),
            "AfterContext": resource_change.get("AfterContext", None)})

        # Prepare result
        result = {
                "StackName": response.get("StackName"),
                "ChangeSetName": response.get("ChangeSetName"),
                "ChangeSetId": response.get("ChangeSetId"),
                "ChangeSetType": response.get("ChangeSetType"),
                "Status": change_set_status,
                "ExecutionStatus": execution_status,
                "StatusReason": status_reason,
                "ResourceChanges": resource_changes
                }
        
        return json.dumps(result, indent=4, default=str)

    except ClientError as e:
        error = e.response.get("Error", {})
        return (
            f"AWS CloudFormation error: "
            f"{error.get('Code', 'Unknown')} - "
            f"{error.get('Message', str(e))}"
        )

    except BotoCoreError as e:
        return f"AWS SDK error: {str(e)}"

    except Exception as e:
        return f"Unexpected error: {str(e)}"