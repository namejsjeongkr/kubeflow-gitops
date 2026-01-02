#!/usr/bin/env python3
"""
Mock Kubeflow Pipelines API server for local testing.

This simple Flask server mimics the Kubeflow Pipelines API endpoints
to allow testing without a real Kubeflow cluster.
"""

import hashlib
import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

from flask import Flask, jsonify, request

app = Flask(__name__)

# In-memory storage
pipelines_db: Dict[str, Dict[str, Any]] = {}
versions_db: Dict[str, List[Dict[str, Any]]] = {}


@app.route("/apis/v1beta1/pipelines", methods=["GET"])
def list_pipelines():
    """List all pipelines."""
    pipelines = list(pipelines_db.values())
    return jsonify({"pipelines": pipelines})


@app.route("/apis/v1beta1/pipelines/<pipeline_id>", methods=["GET"])
def get_pipeline(pipeline_id: str):
    """Get pipeline by ID."""
    if pipeline_id not in pipelines_db:
        return jsonify({"error": "Pipeline not found"}), 404
    return jsonify(pipelines_db[pipeline_id])


@app.route("/apis/v1beta1/pipelines/upload", methods=["POST"])
def upload_pipeline():
    """Upload a new pipeline."""
    try:
        # Handle both form data and files
        name = request.form.get("name")
        description = request.form.get("description", "")

        # Check if uploadfile is in files
        uploadfile = request.files.get("uploadfile")

        if not name:
            print(f"✗ Missing name in request")
            return jsonify({"error": "Missing name parameter"}), 400

        if not uploadfile:
            print(f"✗ Missing uploadfile in request")
            print(f"  Form data: {dict(request.form)}")
            print(f"  Files: {list(request.files.keys())}")
            return jsonify({"error": "Missing uploadfile parameter"}), 400

        # Read the file content (optional, just for validation)
        file_content = uploadfile.read()
        print(f"  Received file: {uploadfile.filename}, size: {len(file_content)} bytes")

        # Generate pipeline ID
        pipeline_id = str(uuid.uuid4())

        # Save pipeline
        pipeline = {
            "id": pipeline_id,
            "name": name,
            "description": description,
            "created_at": datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z'),
        }
        pipelines_db[pipeline_id] = pipeline
        versions_db[pipeline_id] = []

        # Create initial version
        version_id = str(uuid.uuid4())
        version = {
            "id": version_id,
            "name": "v1",
            "created_at": datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z'),
            "description": description,
            "pipeline_id": pipeline_id,
        }
        versions_db[pipeline_id].append(version)

        print(f"✓ Created pipeline: {name} (ID: {pipeline_id})")

        return jsonify(pipeline), 201

    except Exception as e:
        print(f"✗ Error in upload_pipeline: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


@app.route("/apis/v1beta1/pipeline_versions", methods=["GET"])
def list_pipeline_versions():
    """List pipeline versions."""
    pipeline_id = request.args.get("resource_key.id")

    if not pipeline_id or pipeline_id not in versions_db:
        return jsonify({"versions": []})

    versions = versions_db[pipeline_id]
    return jsonify({"versions": versions})


@app.route("/apis/v1beta1/pipeline_versions/upload", methods=["POST"])
def upload_pipeline_version():
    """Upload a new pipeline version."""
    try:
        name = request.form.get("name")
        pipeline_id = request.form.get("pipelineid")
        description = request.form.get("description", "")
        uploadfile = request.files.get("uploadfile")

        if not name or not pipeline_id or not uploadfile:
            print(f"✗ Missing required fields")
            print(f"  name: {name}, pipeline_id: {pipeline_id}, uploadfile: {uploadfile}")
            return jsonify({"error": "Missing required fields"}), 400

        if pipeline_id not in pipelines_db:
            print(f"✗ Pipeline not found: {pipeline_id}")
            return jsonify({"error": "Pipeline not found"}), 404

        # Read the file content (optional, just for validation)
        file_content = uploadfile.read()
        print(f"  Received file: {uploadfile.filename}, size: {len(file_content)} bytes")

        # Create new version
        version_id = str(uuid.uuid4())
        version = {
            "id": version_id,
            "name": name,
            "created_at": datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z'),
            "description": description,
            "pipeline_id": pipeline_id,
        }
        versions_db[pipeline_id].append(version)

        pipeline_name = pipelines_db[pipeline_id]["name"]
        print(f"✓ Created version: {name} for pipeline {pipeline_name}")

        return jsonify(version), 201

    except Exception as e:
        print(f"✗ Error in upload_pipeline_version: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


@app.route("/health", methods=["GET"])
def health():
    """Health check endpoint."""
    return jsonify({"status": "healthy"})


@app.route("/debug", methods=["GET"])
def debug():
    """Debug endpoint to view current state."""
    return jsonify({
        "pipelines": pipelines_db,
        "versions": versions_db,
    })


def main():
    """Run the mock server."""
    import sys

    # Use port 8080 instead of 5000 (AirPlay uses 5000 on macOS)
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8080

    print("=" * 60)
    print("Mock Kubeflow Pipelines API Server")
    print("=" * 60)
    print(f"Running on: http://localhost:{port}")
    print(f"Health check: http://localhost:{port}/health")
    print(f"Debug view: http://localhost:{port}/debug")
    print("\nPress Ctrl+C to stop")
    print("=" * 60)

    app.run(host="0.0.0.0", port=port, debug=True)


if __name__ == "__main__":
    main()
