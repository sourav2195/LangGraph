from langchain_core.tools import tool

@tool
def check_ecs_service(cluster_name: str, service_name: str) -> dict:
    """Get ECS service health, desired task count, running task count,
    and recent deployment status for a named cluster and service."""
    # DEMO ONLY: Replace this simulated response with a read-only
    # boto3 ecs.describe_services() call when connecting to AWS.
    return {
        "source": "SIMULATED DATA - NOT LIVE AWS",
        "cluster": cluster_name,
        "service": service_name,
        "status": "ACTIVE",
        "desired_count": 2,
        "running_count": 1,
        "pending_count": 0,
        "deployment_status": "IN_PROGRESS",
        "events": [
            "service payment-service was unable to place a task",
            "task health check failed"
        ],
    }

@tool
def check_cloudwatch_logs(log_group: str, minutes: int=30) -> dict:
    """Search a CloudWatch log group for recent application errors.
    Use the log group name and look back over the requested number of minutes."""
    # DEMO ONLY: Replace this simulated response with a read-only
    # boto3 logs.filter_log_events() call when connecting to AWS.
    return {
        "source": "SIMULATED DATA - NOT LIVE AWS",
        "log_group": log_group,
        "lookback_minutes": minutes,
        "error_count": 2,
        "events": [
            "ERROR: Database connection timeout",
            "ERROR: Connection refused by database endpoint"
        ],
    }

tools = [check_ecs_service, check_cloudwatch_logs]