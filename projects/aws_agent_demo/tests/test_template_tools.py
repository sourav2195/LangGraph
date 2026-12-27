from aws_tools.template_tools import list_cft_template
from aws_tools.template_tools import read_cft_template

# Tool 1
templates = list_cft_template.invoke({})

print("Available templates:", templates)

# Tool 2
content = read_cft_template.invoke({
    "template_name": "lambda_stack.yaml"
})

print("\nTemplate content:")
print(content)