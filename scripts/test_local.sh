#!/bin/bash
#
# Local testing script for Kubeflow pipeline synchronization.
# This script runs the complete pipeline compilation and sync workflow locally.
#

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo "============================================================"
echo "Kubeflow Pipeline Local Testing"
echo "============================================================"
echo ""

# Check if mock server is running
check_mock_server() {
    echo -e "${YELLOW}Checking mock server...${NC}"
    if curl -s http://localhost:8080/health > /dev/null 2>&1; then
        echo -e "${GREEN}✓ Mock server is running${NC}"
        return 0
    else
        echo -e "${RED}✗ Mock server is not running${NC}"
        echo "Start it with: python scripts/mock_kubeflow_server.py"
        return 1
    fi
}

# Step 1: Check dependencies
echo -e "${YELLOW}Step 1: Checking dependencies${NC}"
python3 -c "import kfp, yaml, requests, flask" 2>/dev/null
if [ $? -ne 0 ]; then
    echo -e "${RED}✗ Missing dependencies${NC}"
    echo "Install with: pip install kfp==2.5.0 pyyaml requests flask"
    exit 1
fi
echo -e "${GREEN}✓ All dependencies installed${NC}"
echo ""

# Step 2: Compile pipelines
echo -e "${YELLOW}Step 2: Compiling pipelines${NC}"
python scripts/compile_pipeline.py .
if [ $? -ne 0 ]; then
    echo -e "${RED}✗ Pipeline compilation failed${NC}"
    exit 1
fi
echo -e "${GREEN}✓ Pipelines compiled successfully${NC}"
echo ""

# Step 3: Check compiled files
echo -e "${YELLOW}Step 3: Verifying compiled files${NC}"
if [ ! -f "compiled/manifest.json" ]; then
    echo -e "${RED}✗ manifest.json not found${NC}"
    exit 1
fi

echo "Compiled pipelines:"
cat compiled/manifest.json | python -m json.tool
echo -e "${GREEN}✓ Compilation artifacts verified${NC}"
echo ""

# Step 4: Test with mock server (if running)
if check_mock_server; then
    echo ""
    echo -e "${YELLOW}Step 4: Testing synchronization with mock server${NC}"

    export KUBEFLOW_API_URL="http://localhost:8080"
    export SERVICE_ACCOUNT_TOKEN="mock-token-for-testing"
    export SERVICE_ACCOUNT_TOKEN_FILE=$(mktemp)
    echo "$SERVICE_ACCOUNT_TOKEN" > $SERVICE_ACCOUNT_TOKEN_FILE

    # Test API client
    echo "Testing Kubeflow API client..."
    python scripts/kubeflow_client.py
    if [ $? -ne 0 ]; then
        echo -e "${RED}✗ API client test failed${NC}"
        rm -f $SERVICE_ACCOUNT_TOKEN_FILE
        exit 1
    fi

    # Test synchronization
    echo ""
    echo "Testing pipeline synchronization..."
    python scripts/sync_pipelines.py compiled/manifest.json
    if [ $? -ne 0 ]; then
        echo -e "${RED}✗ Synchronization test failed${NC}"
        rm -f $SERVICE_ACCOUNT_TOKEN_FILE
        exit 1
    fi

    rm -f $SERVICE_ACCOUNT_TOKEN_FILE
    echo -e "${GREEN}✓ Synchronization test passed${NC}"

    echo ""
    echo -e "${YELLOW}Viewing mock server state:${NC}"
    curl -s http://localhost:8080/debug | python -m json.tool
else
    echo ""
    echo -e "${YELLOW}Skipping synchronization test (mock server not running)${NC}"
fi

echo ""
echo "============================================================"
echo -e "${GREEN}Local Testing Complete!${NC}"
echo "============================================================"
echo ""
echo "Next steps:"
echo "1. Review compiled YAML files in compiled/ directory"
echo "2. If not running, start mock server: python scripts/mock_kubeflow_server.py"
echo "3. Run this script again to test synchronization"
echo "4. When ready, push to GitHub to trigger the actual workflow"
