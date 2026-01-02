#!/usr/bin/env python3
"""
Pipeline compilation and hash calculation script.

This script compiles Kubeflow pipelines and calculates SHA256 hashes
to detect changes for GitOps synchronization.
"""

import hashlib
import json
import sys
from pathlib import Path
from typing import Dict, List, Tuple

import yaml


def compile_pipeline(pipeline_file: Path, output_dir: Path) -> Path:
    """
    Compile a Kubeflow pipeline Python file to YAML.

    Args:
        pipeline_file: Path to the pipeline Python file
        output_dir: Directory to save compiled YAML

    Returns:
        Path to the compiled YAML file

    Raises:
        ImportError: If kfp is not installed
        RuntimeError: If compilation fails
    """
    import subprocess
    import tempfile

    try:
        import kfp
    except ImportError:
        raise ImportError(
            "kfp is not installed. Install with: pip install kfp"
        )

    output_dir.mkdir(parents=True, exist_ok=True)
    output_file = output_dir / f"{pipeline_file.stem}.yaml"

    # Create a temporary script to compile the pipeline
    compile_script = f"""
import sys
sys.path.insert(0, '{pipeline_file.parent}')

from kfp import dsl, compiler

# Import the pipeline module
import {pipeline_file.stem}

# Find the pipeline function
pipeline_func = None
for name in dir({pipeline_file.stem}):
    obj = getattr({pipeline_file.stem}, name)
    if callable(obj) and hasattr(obj, 'pipeline_spec'):
        pipeline_func = obj
        break

if pipeline_func is None:
    # Fallback: look for function with 'pipeline' in name
    for name in dir({pipeline_file.stem}):
        if 'pipeline' in name.lower() and not name.startswith('_'):
            obj = getattr({pipeline_file.stem}, name)
            if callable(obj) and not hasattr(obj, 'component_spec'):
                pipeline_func = obj
                break

if pipeline_func is None:
    raise RuntimeError("No pipeline function found")

# Compile
compiler.Compiler().compile(pipeline_func, '{output_file}')
print("SUCCESS")
"""

    try:
        # Write temporary script
        with tempfile.NamedTemporaryFile(mode='w', suffix='.py', delete=False) as f:
            f.write(compile_script)
            temp_script = f.name

        # Run the compilation script
        result = subprocess.run(
            [sys.executable, temp_script],
            capture_output=True,
            text=True,
            timeout=60
        )

        # Clean up temp file
        Path(temp_script).unlink()

        if result.returncode != 0 or "SUCCESS" not in result.stdout:
            error_msg = result.stderr if result.stderr else result.stdout
            raise RuntimeError(f"Compilation failed: {error_msg}")

        if not output_file.exists():
            raise RuntimeError("Output file was not created")

        print(f"✓ Compiled: {pipeline_file} -> {output_file}")
        return output_file

    except subprocess.TimeoutExpired:
        raise RuntimeError(f"Compilation timeout for {pipeline_file}")
    except Exception as e:
        raise RuntimeError(f"Failed to compile {pipeline_file}: {e}")


def calculate_hash(file_path: Path) -> str:
    """
    Calculate SHA256 hash of a file.

    Args:
        file_path: Path to the file

    Returns:
        SHA256 hash as hex string
    """
    sha256_hash = hashlib.sha256()
    with open(file_path, "rb") as f:
        for byte_block in iter(lambda: f.read(4096), b""):
            sha256_hash.update(byte_block)
    return sha256_hash.hexdigest()


def get_changed_pipelines(base_dir: Path) -> List[Path]:
    """
    Get list of pipeline files that have changed (for demo, returns all).

    In a real scenario, this would use git diff to detect changes.

    Args:
        base_dir: Base directory to search for pipelines

    Returns:
        List of pipeline file paths
    """
    pipelines_dir = base_dir / "pipelines"
    if not pipelines_dir.exists():
        return []

    # Find all Python files that contain pipeline definitions
    return list(pipelines_dir.rglob("*_pipeline.py"))


def generate_manifest(
    compiled_files: List[Tuple[Path, Path, str]]
) -> Dict[str, Dict[str, str]]:
    """
    Generate a manifest of compiled pipelines with their hashes.

    Args:
        compiled_files: List of (source_file, compiled_file, hash) tuples

    Returns:
        Manifest dictionary mapping pipeline names to metadata
    """
    manifest = {}
    for source_file, compiled_file, file_hash in compiled_files:
        pipeline_name = source_file.stem
        manifest[pipeline_name] = {
            "source": str(source_file),
            "compiled": str(compiled_file),
            "hash": file_hash,
        }
    return manifest


def main() -> None:
    """Main entry point for pipeline compilation."""
    if len(sys.argv) < 2:
        print("Usage: compile_pipeline.py <pipelines_directory>", file=sys.stderr)
        sys.exit(1)

    base_dir = Path(sys.argv[1])
    if not base_dir.exists():
        print(f"Error: Directory {base_dir} does not exist", file=sys.stderr)
        sys.exit(1)

    compiled_dir = base_dir / "compiled"
    changed_pipelines = get_changed_pipelines(base_dir)

    if not changed_pipelines:
        print("No pipeline files found to compile")
        return

    print(f"Found {len(changed_pipelines)} pipeline(s) to compile\n")

    compiled_files: List[Tuple[Path, Path, str]] = []

    for pipeline_file in changed_pipelines:
        try:
            compiled_file = compile_pipeline(pipeline_file, compiled_dir)
            file_hash = calculate_hash(compiled_file)
            compiled_files.append((pipeline_file, compiled_file, file_hash))
            print(f"  Hash: {file_hash}\n")
        except Exception as e:
            print(f"✗ Error compiling {pipeline_file}: {e}", file=sys.stderr)
            sys.exit(1)

    # Generate manifest
    manifest = generate_manifest(compiled_files)
    manifest_file = compiled_dir / "manifest.json"
    with open(manifest_file, "w") as f:
        json.dump(manifest, f, indent=2)

    print(f"\n✓ Manifest saved to: {manifest_file}")
    print(f"✓ Successfully compiled {len(compiled_files)} pipeline(s)")


if __name__ == "__main__":
    main()
