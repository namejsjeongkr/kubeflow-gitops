# Kubeflow Pipelines GitOps

This repository manages Kubeflow Pipelines as code using GitOps practices. Pipelines are automatically compiled, validated, and synchronized to the Kubeflow cluster when changes are merged to the main branch.

## Architecture

The pipeline synchronization follows a 7-stage workflow:

1. **GitHub** - PR merged to main branch triggers workflow
2. **GitHub Actions** - Detects changed pipeline files
3. **Compile & Hash** - Compiles pipelines and calculates SHA256 hashes
4. **Kubernetes Authentication** - Uses service account token for API access
5. **RBAC Validation** - Validates permissions against `pipeline-sync-role`
6. **Kubeflow Pipelines API** - Lists and compares existing pipelines
7. **Pipeline Synchronization** - Creates new versions when changes detected

## Prerequisites

- **Python 3.9+**
- **Kubeflow Pipelines** cluster with API access
- **Kubernetes** cluster with RBAC configured
- **GitHub** repository with Actions enabled

## Key Features

- ✅ **GitOps Workflow** - Pipeline as code with automatic deployment
- ✅ **Hash-based Change Detection** - SHA256 hash comparison prevents duplicate versions
- ✅ **Dry-run Mode** - Preview changes before applying (inspired by Terraform)
- ✅ **PR Preview** - Automatic change preview in Pull Request comments
- ✅ **Pipeline Boilerplate Generator** - Quick start for new pipelines
- ✅ **Mock Server** - Local testing without Kubeflow cluster
- ✅ **RBAC Validation** - Secure service account-based authentication

## Repository Structure

```
kubeflow-pipelines/
├── .github/
│   └── workflows/
│       ├── pipeline-validate.yaml  # PR validation workflow
│       ├── pipeline-deploy.yaml    # Deployment workflow
│       └── pipeline-test.yaml      # Integration tests workflow
├── pipelines/
│   └── example_training_pipeline/
│       ├── pipeline.py             # Pipeline definition
│       └── README.md               # Pipeline documentation
├── scripts/
│   ├── compile_pipeline.py         # Pipeline compilation script
│   ├── kubeflow_client.py          # Kubeflow API client
│   ├── sync_pipelines.py           # Pipeline synchronization (with --dry-run)
│   ├── create_pipeline.py          # Pipeline boilerplate generator
│   ├── mock_kubeflow_server.py     # Mock server for local testing
│   └── test_local.sh               # Automated local test script
├── k8s/
│   └── rbac.yaml                   # Kubernetes RBAC configuration
├── compiled/                        # Generated compiled pipelines (gitignored)
└── README.md
```

## Setup

### 1. Install Dependencies

```bash
pip install kfp==2.5.0 pyyaml requests
```

### 2. Configure Kubernetes RBAC

Apply the RBAC configuration to create the service account and roles:

```bash
kubectl apply -f k8s/rbac.yaml
```

This creates:
- `pipeline-sync` ServiceAccount
- `pipeline-sync-role` Role with Kubeflow API permissions
- `pipeline-sync-token` Secret for authentication

### 3. Configure GitHub Secrets

Add the following secrets to your GitHub repository:

- `KUBEFLOW_API_URL` - Kubeflow Pipelines API endpoint (e.g., `https://kubeflow.example.com`)
- `KUBECONFIG_BASE64` - Base64-encoded kubeconfig file for cluster access
- `TEAMS_WEBHOOK_URL` - Microsoft Teams webhook URL for notifications (optional)

To encode your kubeconfig:

```bash
cat ~/.kube/config | base64
```

### 4. Verify Service Account Token

```bash
kubectl get secret pipeline-sync-token -n kubeflow -o jsonpath='{.data.token}' | base64 -d
```

## Usage

### Creating a New Pipeline (Recommended)

Use the pipeline boilerplate generator for quick start:

```bash
# Create a new pipeline with boilerplate code
python scripts/create_pipeline.py training

# This creates:
# pipelines/training_pipeline/
#   ├── pipeline.py
#   └── README.md
```

### Creating a Pipeline Manually

1. Create a new Python file in the `pipelines/` directory with the suffix `_pipeline.py`:

```python
from kfp import dsl

@dsl.component(base_image="python:3.9")
def my_component():
    print("Hello from my component!")

@dsl.pipeline(
    name="my-pipeline",
    description="My example pipeline"
)
def my_pipeline():
    my_component()
```

2. Test compilation locally:

```bash
python scripts/compile_pipeline.py .
```

3. Commit and push to a feature branch:

```bash
git checkout -b feature/new-pipeline
git add pipelines/my_pipeline.py
git commit -m "Add new pipeline"
git push origin feature/new-pipeline
```

4. Create a Pull Request to `main` - GitHub Actions will compile and validate the pipeline

5. Merge the PR - GitHub Actions will automatically sync the pipeline to Kubeflow

### Pipeline Versioning

The system automatically creates new pipeline versions when changes are detected:

- Version names follow the format: `vYYYYMMDD-HHMMSS`
- Each version includes a SHA256 hash in its description
- Identical pipelines (same hash) are skipped to avoid duplicate versions

### Preview Changes (Dry-run Mode)

Preview what changes will be applied without actually deploying:

```bash
# Compile pipelines
python scripts/compile_pipeline.py .

# Preview changes (dry-run)
export KUBEFLOW_API_URL="https://kubeflow.example.com"
export SERVICE_ACCOUNT_TOKEN_FILE="/path/to/token"
python scripts/sync_pipelines.py compiled/manifest.json --dry-run

# Or use --plan (Terraform-style alias)
python scripts/sync_pipelines.py compiled/manifest.json --plan
```

**Output example:**
```
============================================================
PIPELINE SYNCHRONIZATION PLAN (DRY-RUN)
⚠ No changes will be applied
============================================================

Processing pipeline: example_training_pipeline
  New hash: a1b2c3d4...
  [CREATE] New pipeline: example_training_pipeline
  → Dry-run: Would create new pipeline

============================================================
SUMMARY
============================================================
Total pipelines: 1
  [CREATE] New pipelines: 1
  [UPDATE] Updated pipelines: 0
  [SKIP] Unchanged pipelines: 0

⚠ DRY-RUN MODE: No changes were applied
Run without --dry-run to apply these changes
```

### Manual Synchronization

To manually sync pipelines without GitHub Actions:

```bash
# Compile pipelines
python scripts/compile_pipeline.py .

# Sync to Kubeflow
export KUBEFLOW_API_URL="https://kubeflow.example.com"
export SERVICE_ACCOUNT_TOKEN_FILE="/path/to/token"
python scripts/sync_pipelines.py compiled/manifest.json
```

## GitHub Actions Workflows

해당 프로젝트는 **3개의 독립적인 workflow**로 구성되어 있습니다:

### 1. Pipeline Validation (`pipeline-validate.yaml`)
**트리거:** Pull Request to `main`
**목적:** PR 검증 및 변경사항 프리뷰

**단계:**
1. 변경된 파이프라인 파일 감지
2. 파이프라인 컴파일 및 SHA256 해시 계산
3. Dry-run 실행 (변경사항 미리보기)
4. PR에 자동 코멘트 (컴파일 결과 + 배포 프리뷰)

### 2. Pipeline Deployment (`pipeline-deploy.yaml`)
**트리거:** Push to `main`
**목적:** Kubeflow에 실제 배포

**단계:**
1. 변경된 파이프라인 파일 감지
2. 파이프라인 컴파일 및 SHA256 해시 계산
3. Kubernetes 인증 (서비스 어카운트 토큰)
4. RBAC 권한 검증
5. Kubeflow로 파이프라인 동기화
6. Teams 알림 전송 (성공/실패)

### 3. Pipeline Integration Tests (`pipeline-test.yaml`)
**트리거:** 수동 실행 또는 매주 월요일 오전 9시 (KST)
**목적:** Mock 서버를 통한 통합 테스트

**단계:**
1. Mock Kubeflow 서버 시작
2. 파이프라인 컴파일 테스트
3. Dry-run 모드 테스트
4. 실제 동기화 테스트
5. Mock 서버 상태 검증

### Pull Request Preview

When you create a PR, GitHub Actions will automatically:
- ✅ Compile all changed pipelines
- ✅ Calculate SHA256 hashes
- ✅ Run dry-run against Kubeflow (if `KUBEFLOW_PREVIEW_TOKEN` is configured)
- ✅ Comment on the PR with compilation results and synchronization plan

**Example PR Comment:**
```markdown
## 🔍 Pipeline Synchronization Preview

> **Dry-run mode**: No changes will be applied to Kubeflow.
> Merge this PR to deploy the changes.

### 📦 Compilation Results

| Pipeline | SHA256 Hash |
|----------|-------------|
| **example_training_pipeline** | `a1b2c3d4e5f6g7h8...` |

✓ All pipelines compiled successfully

### 📋 Synchronization Plan

[CREATE] example_training_pipeline
  Would create new pipeline

---
💡 **Next steps:**
- Review the compilation results and synchronization plan above
- Merge this PR to automatically deploy to Kubeflow
```

### Artifacts

Compiled pipelines are uploaded as GitHub Actions artifacts:
- Artifact name: `compiled-pipelines`
- Retention: 30 days
- Contents: YAML files and manifest.json

## Pipeline Hash Comparison

The synchronization logic compares SHA256 hashes:

1. Calculate hash of newly compiled pipeline YAML
2. Fetch latest version hash from Kubeflow API
3. If hashes differ → create new version
4. If hashes match → skip (no changes)

This ensures only meaningful changes trigger new versions.

## RBAC Permissions

The `pipeline-sync-role` requires the following permissions:

```yaml
rules:
  - apiGroups: ["pipelines.kubeflow.org"]
    resources: ["pipelines", "pipelineversions"]
    verbs: ["get", "list", "create", "update", "patch"]

  - apiGroups: ["argoproj.io"]
    resources: ["workflows"]
    verbs: ["get", "list", "create"]
```

## Notifications

The workflow sends notifications to Microsoft Teams:

- **Success** - When pipelines are synchronized successfully
- **Failure** - When compilation, validation, or sync fails

Configure by setting the `TEAMS_WEBHOOK_URL` secret.

## Troubleshooting

### Pipeline Compilation Fails

Check the pipeline syntax and ensure all components are properly decorated:

```bash
python scripts/compile_pipeline.py .
```

### RBAC Permission Denied

Verify the service account has the correct role binding:

```bash
kubectl get rolebinding pipeline-sync-binding -n kubeflow -o yaml
```

### API Connection Error

Verify the Kubeflow API URL and network connectivity:

```bash
export KUBEFLOW_API_URL="https://kubeflow.example.com"
python scripts/kubeflow_client.py
```

### Hash Mismatch Issues

The hash is calculated from the compiled YAML file. If pipelines keep creating new versions:

1. Check for non-deterministic elements in the pipeline (timestamps, random values)
2. Verify the compilation process is deterministic
3. Review the manifest.json for hash consistency

## Development

### Running Tests Locally

See [docs/LOCAL_TESTING.md](docs/LOCAL_TESTING.md) for comprehensive local testing guide.

**Quick Start (Mock Server):**

```bash
# Terminal 1: Start mock Kubeflow API server
pip install flask
python scripts/mock_kubeflow_server.py

# Terminal 2: Run automated tests
pip install kfp==2.5.0 pyyaml requests
chmod +x scripts/test_local.sh
./scripts/test_local.sh
```

**Manual Testing:**

```bash
# Compile a specific pipeline
python scripts/compile_pipeline.py .

# Test Kubeflow client (with mock server)
export KUBEFLOW_API_URL="http://localhost:5000"
export SERVICE_ACCOUNT_TOKEN="mock-token"
export SERVICE_ACCOUNT_TOKEN_FILE="/tmp/mock-token"
echo "mock-token" > /tmp/mock-token
python scripts/kubeflow_client.py

# Test synchronization
python scripts/sync_pipelines.py compiled/manifest.json
```

### Adding Custom Components

Create reusable components in a separate directory:

```
pipelines/
├── components/
│   ├── data_processing.py
│   └── model_training.py
└── training_pipeline.py
```

Import components in your pipeline:

```python
from pipelines.components.data_processing import preprocess_data

@dsl.pipeline(name="my-pipeline")
def my_pipeline():
    preprocess_data()
```

## Best Practices

1. **Naming Convention** - Use descriptive names ending with `_pipeline.py`
2. **Documentation** - Add docstrings to all pipelines and components
3. **Testing** - Compile locally before pushing
4. **Version Control** - Commit only source code, not compiled YAML
5. **Parameters** - Use pipeline parameters for configurability
6. **Reusability** - Create shared components for common operations

## References

- [Kubeflow Pipelines Documentation](https://www.kubeflow.org/docs/components/pipelines/)
- [KFP SDK Documentation](https://kubeflow-pipelines.readthedocs.io/)
- [GitHub Actions Documentation](https://docs.github.com/en/actions)
