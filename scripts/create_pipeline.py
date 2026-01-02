#!/usr/bin/env python3
"""
Pipeline boilerplate generator.

This script creates a new pipeline with the standard project structure,
inspired by KRSH's `krsh create pipeline` command.
"""

import argparse
import sys
from pathlib import Path


def create_pipeline(name: str, base_dir: Path = Path(".")) -> None:
    """
    Create a new pipeline with boilerplate code and configuration.

    Args:
        name: Name of the pipeline (e.g., "training_pipeline")
        base_dir: Base directory for the project
    """
    # Validate name
    if not name.replace("_", "").replace("-", "").isalnum():
        print(f"Error: Pipeline name '{name}' contains invalid characters", file=sys.stderr)
        print("Use only letters, numbers, underscores, and hyphens", file=sys.stderr)
        sys.exit(1)

    # Normalize name (replace hyphens with underscores for Python)
    python_name = name.replace("-", "_")
    pipeline_dir = base_dir / "pipelines" / f"{python_name}_pipeline"

    # Check if pipeline already exists
    if pipeline_dir.exists():
        print(f"Error: Pipeline directory already exists: {pipeline_dir}", file=sys.stderr)
        sys.exit(1)

    # Create directory
    pipeline_dir.mkdir(parents=True, exist_ok=True)

    # Create pipeline.py
    pipeline_py = pipeline_dir / "pipeline.py"
    pipeline_py.write_text(f'''"""
{python_name} pipeline for Kubeflow.

This pipeline demonstrates how to structure a Kubeflow pipeline with
components and parameter handling.
"""

from kfp import dsl


@dsl.component(
    base_image="python:3.9",
    packages_to_install=["pandas"]
)
def example_component(input_data: str) -> str:
    """Example component - replace with your own logic."""
    import json

    # Your component logic here
    result = {{
        "status": "success",
        "input": input_data,
        "message": "Component executed successfully"
    }}

    return json.dumps(result)


@dsl.pipeline(
    name="{python_name}-pipeline",
    description="TODO: Add pipeline description"
)
def {python_name}_pipeline(
    input_parameter: str = "default_value"
):
    """
    Main pipeline definition.

    Args:
        input_parameter: Description of the parameter
    """
    # Define your pipeline workflow here
    task1 = example_component(input_data=input_parameter)

    # Add more components and define dependencies
    # task2 = another_component(input_data=task1.output)


if __name__ == "__main__":
    # For local testing
    from kfp import compiler

    compiler.Compiler().compile(
        pipeline_func={python_name}_pipeline,
        package_path="{python_name}_pipeline.yaml"
    )
    print("Pipeline compiled successfully!")
''')

    # Create README.md
    readme = pipeline_dir / "README.md"
    readme.write_text(f'''# {python_name.replace("_", " ").title()} Pipeline

## Description

TODO: Add detailed description of what this pipeline does.

## Parameters

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `input_parameter` | string | `"default_value"` | TODO: Describe parameter |

## Components

### example_component

TODO: Describe what this component does.

**Inputs:**
- `input_data`: TODO

**Outputs:**
- JSON string with processing results

## Usage

### Local Testing

Compile the pipeline locally:

```bash
cd {pipeline_dir}
python pipeline.py
```

### Deploy to Kubeflow

Commit and push to trigger the GitHub Actions workflow:

```bash
git add .
git commit -m "Add {python_name} pipeline"
git push
```

## Development

TODO: Add development notes, testing instructions, etc.
''')

    print("=" * 60)
    print(f"✓ Created pipeline: {python_name}_pipeline")
    print("=" * 60)
    print(f"\nLocation: {pipeline_dir}")
    print(f"\nFiles created:")
    print(f"  - pipeline.py   (Main pipeline definition)")
    print(f"  - README.md     (Documentation)")
    print(f"\nNext steps:")
    print(f"  1. cd {pipeline_dir}")
    print(f"  2. Edit pipeline.py to implement your pipeline logic")
    print(f"  3. Update README.md with pipeline documentation")
    print(f"  4. Test locally: python pipeline.py")
    print(f"  5. Compile: python scripts/compile_pipeline.py .")
    print(f"  6. Commit and push to deploy via GitHub Actions")
    print()


def main() -> None:
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="Create a new Kubeflow pipeline with boilerplate code",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Create a training pipeline
  python scripts/create_pipeline.py training

  # Create an inference pipeline
  python scripts/create_pipeline.py inference

  # Create a data processing pipeline
  python scripts/create_pipeline.py data-processing
        """
    )
    parser.add_argument(
        "name",
        help="Name of the pipeline (e.g., 'training', 'inference')"
    )
    parser.add_argument(
        "--dir",
        type=Path,
        default=Path("."),
        help="Base directory for the project (default: current directory)"
    )

    args = parser.parse_args()
    create_pipeline(args.name, args.dir)


if __name__ == "__main__":
    main()
