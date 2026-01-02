#!/usr/bin/env python3
"""
Kubeflow Pipelines API client for pipeline synchronization.

This script handles authentication and interaction with the Kubeflow Pipelines API
to create, update, and manage pipeline versions.
"""

import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

import requests


class KubeflowClient:
    """Client for interacting with Kubeflow Pipelines API."""

    def __init__(
        self,
        api_url: str,
        namespace: str = "kubeflow",
        service_account_token: Optional[str] = None,
    ):
        """
        Initialize Kubeflow client.

        Args:
            api_url: Kubeflow Pipelines API URL
            namespace: Kubernetes namespace
            service_account_token: Service account token for authentication
        """
        self.api_url = api_url.rstrip("/")
        self.namespace = namespace
        self.session = requests.Session()

        # Set up authentication
        if service_account_token:
            self.session.headers.update({
                "Authorization": f"Bearer {service_account_token}"
            })

        self.session.headers.update({
            "Content-Type": "application/json"
        })

    def validate_rbac(self) -> bool:
        """
        Validate RBAC permissions by attempting to list pipelines.

        Returns:
            True if permissions are valid, False otherwise
        """
        try:
            response = self.session.get(
                f"{self.api_url}/apis/v1beta1/pipelines",
                params={"page_size": 1}
            )
            response.raise_for_status()
            print("✓ RBAC validation successful")
            return True
        except requests.exceptions.RequestException as e:
            print(f"✗ RBAC validation failed: {e}", file=sys.stderr)
            return False

    def list_pipelines(self) -> List[Dict[str, Any]]:
        """
        List all pipelines.

        Returns:
            List of pipeline metadata dictionaries
        """
        try:
            response = self.session.get(
                f"{self.api_url}/apis/v1beta1/pipelines",
                params={"page_size": 100}
            )
            response.raise_for_status()
            data = response.json()
            return data.get("pipelines", [])
        except requests.exceptions.RequestException as e:
            print(f"Error listing pipelines: {e}", file=sys.stderr)
            return []

    def get_pipeline_by_name(self, name: str) -> Optional[Dict[str, Any]]:
        """
        Get pipeline by name.

        Args:
            name: Pipeline name

        Returns:
            Pipeline metadata dictionary or None if not found
        """
        pipelines = self.list_pipelines()
        for pipeline in pipelines:
            if pipeline.get("name") == name:
                return pipeline
        return None

    def get_pipeline_versions(self, pipeline_id: str) -> List[Dict[str, Any]]:
        """
        Get all versions of a pipeline.

        Args:
            pipeline_id: Pipeline ID

        Returns:
            List of pipeline version dictionaries
        """
        try:
            response = self.session.get(
                f"{self.api_url}/apis/v1beta1/pipeline_versions",
                params={"resource_key.type": "PIPELINE", "resource_key.id": pipeline_id}
            )
            response.raise_for_status()
            data = response.json()
            return data.get("versions", [])
        except requests.exceptions.RequestException as e:
            print(f"Error getting pipeline versions: {e}", file=sys.stderr)
            return []

    def get_latest_version_hash(self, pipeline_id: str) -> Optional[str]:
        """
        Get the hash of the latest pipeline version.

        Args:
            pipeline_id: Pipeline ID

        Returns:
            Hash string or None if no versions exist
        """
        versions = self.get_pipeline_versions(pipeline_id)
        if not versions:
            return None

        # Sort by created_at descending
        latest = max(versions, key=lambda v: v.get("created_at", ""))

        # Hash is stored in the description field for this implementation
        description = latest.get("description", "")
        if description.startswith("Hash: "):
            return description.replace("Hash: ", "").strip()

        return None

    def create_pipeline(self, name: str, description: str, pipeline_yaml: Path) -> Optional[str]:
        """
        Create a new pipeline.

        Args:
            name: Pipeline name
            description: Pipeline description
            pipeline_yaml: Path to compiled pipeline YAML

        Returns:
            Pipeline ID or None if creation failed
        """
        try:
            # Read file content
            with open(pipeline_yaml, "rb") as f:
                file_content = f.read()

            # Prepare multipart form data
            files = {
                "uploadfile": (pipeline_yaml.name, file_content, "application/x-yaml")
            }
            data = {
                "name": name,
                "description": description
            }

            # Remove Content-Type header to let requests set it with boundary
            headers = dict(self.session.headers)
            headers.pop("Content-Type", None)

            response = requests.post(
                f"{self.api_url}/apis/v1beta1/pipelines/upload",
                data=data,
                files=files,
                headers=headers
            )
            response.raise_for_status()
            result = response.json()
            return result.get("id")
        except requests.exceptions.RequestException as e:
            print(f"Error creating pipeline: {e}", file=sys.stderr)
            if hasattr(e, 'response') and e.response is not None:
                print(f"Response status: {e.response.status_code}", file=sys.stderr)
                print(f"Response body: {e.response.text}", file=sys.stderr)
            return None

    def create_pipeline_version(
        self,
        pipeline_id: str,
        version_name: str,
        pipeline_yaml: Path,
        pipeline_hash: str
    ) -> Optional[str]:
        """
        Create a new version of an existing pipeline.

        Args:
            pipeline_id: Pipeline ID
            version_name: Version name
            pipeline_yaml: Path to compiled pipeline YAML
            pipeline_hash: SHA256 hash of the pipeline

        Returns:
            Version ID or None if creation failed
        """
        try:
            # Read file content
            with open(pipeline_yaml, "rb") as f:
                file_content = f.read()

            # Prepare multipart form data
            files = {
                "uploadfile": (pipeline_yaml.name, file_content, "application/x-yaml")
            }
            data = {
                "name": version_name,
                "pipelineid": pipeline_id,
                "description": f"Hash: {pipeline_hash}"
            }

            # Remove Content-Type header to let requests set it with boundary
            headers = dict(self.session.headers)
            headers.pop("Content-Type", None)

            response = requests.post(
                f"{self.api_url}/apis/v1beta1/pipeline_versions/upload",
                data=data,
                files=files,
                headers=headers
            )
            response.raise_for_status()
            result = response.json()
            return result.get("id")
        except requests.exceptions.RequestException as e:
            print(f"Error creating pipeline version: {e}", file=sys.stderr)
            if hasattr(e, 'response') and e.response is not None:
                print(f"Response status: {e.response.status_code}", file=sys.stderr)
                print(f"Response body: {e.response.text}", file=sys.stderr)
            return None


def main() -> None:
    """Main entry point for Kubeflow API client."""
    api_url = os.getenv("KUBEFLOW_API_URL")
    if not api_url:
        print("Error: KUBEFLOW_API_URL environment variable not set", file=sys.stderr)
        sys.exit(1)

    token_file = os.getenv("SERVICE_ACCOUNT_TOKEN_FILE", "/var/run/secrets/kubernetes.io/serviceaccount/token")
    token = None

    if Path(token_file).exists():
        with open(token_file) as f:
            token = f.read().strip()

    client = KubeflowClient(api_url, service_account_token=token)

    if not client.validate_rbac():
        sys.exit(1)

    print("\nListing pipelines:")
    pipelines = client.list_pipelines()
    for pipeline in pipelines:
        print(f"  - {pipeline.get('name')} (ID: {pipeline.get('id')})")


if __name__ == "__main__":
    main()
