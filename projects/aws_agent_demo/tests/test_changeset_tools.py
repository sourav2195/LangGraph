from aws_tools.changeset_tools import create_cft_change_set

result = create_cft_change_set.invoke({
    "stack_name": "my-lambda-stack",
    "template_name": "lambda_stack.yaml",
    "change_set_type": "CREATE",
    "parameters": {},
    "capabilities": ["CAPABILITY_NAMED_IAM"]
})

print(result)