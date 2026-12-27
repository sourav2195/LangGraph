from langchain_core.tools import tool
from pathlib import Path


BASEDIR = Path(__file__).resolve().parents[1]
CFT_DIR = BASEDIR / "cloudformation"
print(CFT_DIR)

@tool
def list_cft_template()->list[str]:
    """
    List all available AWS CloudFormation templates. Use this tool to discover available templates before
    deploying AWS infrastructure.
    """
    if not CFT_DIR.exists():
        return ["ERROR: CloudFormation directory not found."]
    
    template = [
        str(file.relative_to(CFT_DIR))
        for file in CFT_DIR.rglob("*")
        if file.is_file()
        and file.suffix.lower() in [".yaml", ".yml", ".json"]
    ]

    if not template:
        return ["No CloudFormation templates found."]

    return sorted(template)


@tool
def read_cft_template(template_name: str) -> str:
    """
    Read the contents of an available CloudFormation template.
    Args: template_name: Relative path of the template returned by list_cft_templates().
    """
    try:
        template_path = (CFT_DIR/template_name).resolve()

        # Prevent access outside the CloudFormation directory
        if not template_path.is_relative_to(CFT_DIR.resolve()):
            return "Error: Invalide template path"

         # Check whether template exists
        if not template_path.is_file():
            return f"ERROR: Template not found: {template_name}"
        
        # Allow only valid files
        if template_path.suffix.lower() not in [".yaml", ".yml", ".json"]:
             return "ERROR: Only YAML snd Json templates are supported."

        # Read template content
        content = template_path.read_text(encoding="utf-8")
        return content

    except OSError as e:
        return f"ERROR: Unable to read template: {str(e)}"
