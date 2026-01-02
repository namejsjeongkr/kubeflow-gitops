#!/usr/bin/env python3
"""
Pipeline synchronization script.

This script synchronizes compiled pipelines to Kubeflow Pipelines
by comparing hashes and creating new versions when changes are detected.
"""

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional

from kubeflow_client import KubeflowClient


def preview_pipeline_changes(
    client: KubeflowClient,
    pipeline_name: str,
    manifest_entry: Dict[str, str]
) -> Dict[str, any]:
    """
    Preview changes that would be made to a pipeline (dry-run).

    Args:
        client: KubeflowClient instance
        pipeline_name: Name of the pipeline
        manifest_entry: Manifest entry containing source, compiled path, and hash

    Returns:
        Dictionary with action type and details
    """
    new_hash = manifest_entry["hash"]
    existing_pipeline = client.get_pipeline_by_name(pipeline_name)

    if existing_pipeline is None:
        return {
            "action": "CREATE",
            "pipeline_name": pipeline_name,
            "hash": new_hash,
            "reason": "Pipeline does not exist"
        }

    pipeline_id = existing_pipeline["id"]
    latest_hash = client.get_latest_version_hash(pipeline_id)

    if latest_hash == new_hash:
        return {
            "action": "SKIP",
            "pipeline_name": pipeline_name,
            "hash": new_hash,
            "reason": "No changes detected"
        }

    return {
        "action": "UPDATE",
        "pipeline_name": pipeline_name,
        "old_hash": latest_hash,
        "new_hash": new_hash,
        "reason": "Hash changed"
    }


def sync_pipeline(
    client: KubeflowClient,
    pipeline_name: str,
    manifest_entry: Dict[str, str],
    dry_run: bool = False
) -> bool:
    """
    Sync a single pipeline to Kubeflow.

    Args:
        client: KubeflowClient instance
        pipeline_name: Name of the pipeline
        manifest_entry: Manifest entry containing source, compiled path, and hash
        dry_run: If True, only preview changes without applying them

    Returns:
        True if sync was successful, False otherwise
    """
    compiled_path = Path(manifest_entry["compiled"])
    new_hash = manifest_entry["hash"]

    print(f"\nProcessing pipeline: {pipeline_name}")
    print(f"  New hash: {new_hash}")

    # Check if pipeline exists
    existing_pipeline = client.get_pipeline_by_name(pipeline_name)

    if existing_pipeline is None:
        # Create new pipeline
        print(f"  [CREATE] New pipeline: {pipeline_name}")

        if dry_run:
            print(f"  → Dry-run: Would create new pipeline")
            return True

        pipeline_id = client.create_pipeline(
            name=pipeline_name,
            description=f"Hash: {new_hash}",
            pipeline_yaml=compiled_path
        )

        if pipeline_id:
            print(f"  ✓ Pipeline created with ID: {pipeline_id}")
            return True
        else:
            print(f"  ✗ Failed to create pipeline", file=sys.stderr)
            return False

    # Pipeline exists, check if update is needed
    pipeline_id = existing_pipeline["id"]
    latest_hash = client.get_latest_version_hash(pipeline_id)

    print(f"  Existing hash: {latest_hash}")

    if latest_hash == new_hash:
        print(f"  [SKIP] No changes detected")
        return True

    # Create new version
    version_name = f"v{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}"
    print(f"  [UPDATE] Creating new version: {version_name}")
    print(f"  Hash change: {latest_hash[:8]}... → {new_hash[:8]}...")

    if dry_run:
        print(f"  → Dry-run: Would create version {version_name}")
        return True

    version_id = client.create_pipeline_version(
        pipeline_id=pipeline_id,
        version_name=version_name,
        pipeline_yaml=compiled_path,
        pipeline_hash=new_hash
    )

    if version_id:
        print(f"  ✓ Version created with ID: {version_id}")
        return True
    else:
        print(f"  ✗ Failed to create version", file=sys.stderr)
        return False


def main() -> None:
    """Main entry point for pipeline synchronization."""
    parser = argparse.ArgumentParser(
        description="Synchronize Kubeflow pipelines from manifest",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Normal synchronization
  python sync_pipelines.py compiled/manifest.json

  # Dry-run mode (preview changes only)
  python sync_pipelines.py compiled/manifest.json --dry-run

  # Plan mode (alias for dry-run)
  python sync_pipelines.py compiled/manifest.json --plan
        """
    )
    parser.add_argument(
        "manifest",
        type=Path,
        help="Path to manifest.json file"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Preview changes without applying them"
    )
    parser.add_argument(
        "--plan",
        action="store_true",
        help="Alias for --dry-run (Terraform-style)"
    )

    args = parser.parse_args()
    dry_run = args.dry_run or args.plan

    if not args.manifest.exists():
        print(f"Error: Manifest file {args.manifest} does not exist", file=sys.stderr)
        sys.exit(1)

    # Load manifest
    with open(args.manifest) as f:
        manifest = json.load(f)

    # Initialize Kubeflow client
    api_url = os.getenv("KUBEFLOW_API_URL")
    if not api_url:
        print("Error: KUBEFLOW_API_URL environment variable not set", file=sys.stderr)
        sys.exit(1)

    token_file = os.getenv("SERVICE_ACCOUNT_TOKEN_FILE")
    token = None

    if token_file and Path(token_file).exists():
        with open(token_file) as f:
            token = f.read().strip()

    client = KubeflowClient(api_url, service_account_token=token)

    # Validate RBAC
    if not client.validate_rbac():
        sys.exit(1)

    # Header
    print("\n" + "=" * 60)
    if dry_run:
        print("PIPELINE SYNCHRONIZATION PLAN (DRY-RUN)")
        print("⚠ No changes will be applied")
    else:
        print("PIPELINE SYNCHRONIZATION")
    print("=" * 60)

    # Sync each pipeline
    results: List[bool] = []
    actions = {"CREATE": 0, "UPDATE": 0, "SKIP": 0}

    for pipeline_name, manifest_entry in manifest.items():
        # Preview to determine action
        preview = preview_pipeline_changes(client, pipeline_name, manifest_entry)
        actions[preview["action"]] += 1

        # Execute sync
        success = sync_pipeline(client, pipeline_name, manifest_entry, dry_run=dry_run)
        results.append(success)

    # Summary
    print("\n" + "=" * 60)
    print("SUMMARY")
    print("=" * 60)
    print(f"Total pipelines: {len(results)}")
    print(f"  [CREATE] New pipelines: {actions['CREATE']}")
    print(f"  [UPDATE] Updated pipelines: {actions['UPDATE']}")
    print(f"  [SKIP] Unchanged pipelines: {actions['SKIP']}")
    print(f"\nResults:")
    print(f"  Successful: {sum(results)}")
    print(f"  Failed: {len(results) - sum(results)}")

    if dry_run:
        print("\n⚠ DRY-RUN MODE: No changes were applied")
        print("Run without --dry-run to apply these changes")
        sys.exit(0)

    if all(results):
        print("\n✓ All pipelines synchronized successfully")
        sys.exit(0)
    else:
        print("\n✗ Some pipelines failed to synchronize", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
