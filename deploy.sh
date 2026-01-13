#!/bin/bash
# Deploy Support Automation to Cloud Run
#
# This deploys TWO services:
#   1. jira-mcp-server - MCP server with JIRA tools
#   2. support-automation - Webhook handler + agent
#
# Prerequisites:
#   1. gcloud CLI installed and authenticated
#   2. Docker running
#   3. APIs enabled: Cloud Run, Artifact Registry, Secret Manager
#
# Usage:
#   ./deploy.sh              # Full deployment (both services)
#   ./deploy.sh --mcp        # Only deploy MCP server
#   ./deploy.sh --webhook    # Only deploy webhook handler
#   ./deploy.sh --secrets    # Only set up secrets

set -e  # Exit on error

# Configuration
PROJECT_ID=$(gcloud config get-value project)
REGION=$(gcloud config get-value run/region 2>/dev/null || echo "europe-north1")
REPO_NAME="support-automation"

# Service names
MCP_SERVICE="jira-mcp-server"
WEBHOOK_SERVICE="support-automation"

echo "=============================================="
echo "  SUPPORT AUTOMATION - CLOUD RUN DEPLOYMENT"
echo "=============================================="
echo ""
echo "Project:  $PROJECT_ID"
echo "Region:   $REGION"
echo ""

# Parse arguments
ONLY_SECRETS=false
ONLY_MCP=false
ONLY_WEBHOOK=false

for arg in "$@"; do
    case $arg in
        --secrets) ONLY_SECRETS=true ;;
        --mcp) ONLY_MCP=true ;;
        --webhook) ONLY_WEBHOOK=true ;;
    esac
done

# ============================================
# STEP 1: Create secrets (if not exist)
# ============================================
create_secrets() {
    echo "📦 Setting up secrets..."
    
    # Check if secrets exist, create if not
    for secret in JIRA_SITE JIRA_EMAIL JIRA_API_TOKEN JIRA_PROJECT GOOGLE_API_KEY; do
        if ! gcloud secrets describe $secret --project=$PROJECT_ID &>/dev/null; then
            echo "   Creating secret: $secret"
            gcloud secrets create $secret --replication-policy="automatic" --project=$PROJECT_ID
            echo "   ⚠️  Please add value for $secret:"
            echo "      gcloud secrets versions add $secret --data-file=-"
            echo "      (paste value, then Ctrl+D)"
        else
            echo "   ✓ Secret exists: $secret"
        fi
    done
    
    echo ""
    echo "To update a secret value:"
    echo "  echo -n 'your-value' | gcloud secrets versions add SECRET_NAME --data-file=-"
    echo ""
}

# ============================================
# STEP 2: Create Artifact Registry repo
# ============================================
create_repo() {
    echo "📦 Setting up Artifact Registry..."
    
    if ! gcloud artifacts repositories describe $REPO_NAME --location=$REGION --project=$PROJECT_ID &>/dev/null; then
        echo "   Creating repository: $REPO_NAME"
        gcloud artifacts repositories create $REPO_NAME \
            --repository-format=docker \
            --location=$REGION \
            --project=$PROJECT_ID
    else
        echo "   ✓ Repository exists: $REPO_NAME"
    fi
    echo ""
}

# ============================================
# STEP 3: Deploy MCP Server
# ============================================
deploy_mcp() {
    echo "🔨 Building MCP server image..."
    
    MCP_IMAGE="${REGION}-docker.pkg.dev/${PROJECT_ID}/${REPO_NAME}/${MCP_SERVICE}:latest"
    
    # Configure Docker for Artifact Registry
    gcloud auth configure-docker ${REGION}-docker.pkg.dev --quiet
    
    # Build and push
    docker build -f Dockerfile.mcp -t $MCP_IMAGE .
    docker push $MCP_IMAGE
    
    echo "🚀 Deploying MCP server to Cloud Run..."
    
    gcloud run deploy $MCP_SERVICE \
        --image=$MCP_IMAGE \
        --platform=managed \
        --region=$REGION \
        --port=8081 \
        --allow-unauthenticated \
        --set-secrets="JIRA_SITE=JIRA_SITE:latest,JIRA_EMAIL=JIRA_EMAIL:latest,JIRA_API_TOKEN=JIRA_API_TOKEN:latest,JIRA_PROJECT=JIRA_PROJECT:latest" \
        --memory=512Mi \
        --cpu=1 \
        --timeout=300 \
        --min-instances=0 \
        --max-instances=3 \
        --project=$PROJECT_ID
    
    # Get the URL
    MCP_URL=$(gcloud run services describe $MCP_SERVICE --region=$REGION --project=$PROJECT_ID --format='value(status.url)')
    echo "   ✓ MCP Server: $MCP_URL"
    echo ""
}

# ============================================
# STEP 4: Deploy Webhook Handler
# ============================================
deploy_webhook() {
    echo "🔨 Building webhook handler image..."
    
    WEBHOOK_IMAGE="${REGION}-docker.pkg.dev/${PROJECT_ID}/${REPO_NAME}/${WEBHOOK_SERVICE}:latest"
    
    # Configure Docker for Artifact Registry
    gcloud auth configure-docker ${REGION}-docker.pkg.dev --quiet
    
    # Build and push
    docker build -f Dockerfile.cloudrun -t $WEBHOOK_IMAGE .
    docker push $WEBHOOK_IMAGE
    
    # Get MCP server URL (must be deployed first)
    MCP_URL=$(gcloud run services describe $MCP_SERVICE --region=$REGION --project=$PROJECT_ID --format='value(status.url)' 2>/dev/null || echo "")
    
    if [ -z "$MCP_URL" ]; then
        echo "❌ Error: MCP server not deployed. Run ./deploy.sh --mcp first."
        exit 1
    fi
    
    echo "🚀 Deploying webhook handler to Cloud Run..."
    echo "   JIRA MCP Server URL: ${MCP_URL}/mcp"
    
    gcloud run deploy $WEBHOOK_SERVICE \
        --image=$WEBHOOK_IMAGE \
        --platform=managed \
        --region=$REGION \
        --port=8080 \
        --allow-unauthenticated \
        --set-secrets="JIRA_SITE=JIRA_SITE:latest,JIRA_EMAIL=JIRA_EMAIL:latest,JIRA_API_TOKEN=JIRA_API_TOKEN:latest,JIRA_PROJECT=JIRA_PROJECT:latest,GOOGLE_API_KEY=GOOGLE_API_KEY:latest" \
        --set-env-vars="JIRA_MCP_SERVER_URL=${MCP_URL}/mcp" \
        --memory=512Mi \
        --cpu=1 \
        --timeout=300 \
        --concurrency=10 \
        --min-instances=0 \
        --max-instances=3 \
        --project=$PROJECT_ID
    
    # Get the URL
    WEBHOOK_URL=$(gcloud run services describe $WEBHOOK_SERVICE --region=$REGION --project=$PROJECT_ID --format='value(status.url)')
    
    echo ""
    echo "=============================================="
    echo "  ✅ DEPLOYMENT COMPLETE"
    echo "=============================================="
    echo ""
    echo "MCP Server:     $MCP_URL"
    echo "Webhook Handler: $WEBHOOK_URL"
    echo ""
    echo "JIRA Webhook URL: ${WEBHOOK_URL}/webhook/jira"
    echo ""
    echo "Test with:"
    echo "  curl ${WEBHOOK_URL}/"
    echo ""
}

# ============================================
# Main
# ============================================

if [ "$ONLY_SECRETS" = true ]; then
    create_secrets
    exit 0
fi

if [ "$ONLY_MCP" = true ]; then
    create_repo
    deploy_mcp
    exit 0
fi

if [ "$ONLY_WEBHOOK" = true ]; then
    create_repo
    deploy_webhook
    exit 0
fi

# Full deployment (both services)
create_secrets
create_repo
deploy_mcp
deploy_webhook
