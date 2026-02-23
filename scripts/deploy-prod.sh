#!/bin/bash
# =============================================================================
# Wraith Production Deployment Script
# =============================================================================
# Usage: ./scripts/deploy-prod.sh [command]
# Commands: start, stop, restart, status, logs, build
# =============================================================================

set -e

COMPOSE_FILE="docker-compose.prod.yml"
PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

cd "$PROJECT_DIR"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

log_info() {
    echo -e "${GREEN}[INFO]${NC} $1"
}

log_warn() {
    echo -e "${YELLOW}[WARN]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

check_prerequisites() {
    log_info "Checking prerequisites..."

    # Check Docker
    if ! command -v docker &> /dev/null; then
        log_error "Docker is not installed"
        exit 1
    fi

    # Check Docker Compose
    if ! docker compose version &> /dev/null; then
        log_error "Docker Compose is not installed"
        exit 1
    fi

    # Check SSL certificates
    if [ ! -f "infrastructure/nginx/ssl/fullchain.pem" ] || [ ! -f "infrastructure/nginx/ssl/privkey.pem" ]; then
        log_error "SSL certificates not found. Run: ./infrastructure/scripts/generate-ssl.sh"
        exit 1
    fi

    # Check .env file
    if [ ! -f ".env" ]; then
        log_error ".env file not found. Copy .env.production and configure it."
        exit 1
    fi

    log_info "Prerequisites check passed"
}

start() {
    check_prerequisites
    log_info "Starting Wraith production stack..."
    docker compose -f "$COMPOSE_FILE" up -d
    log_info "Stack started. Waiting for services to be healthy..."
    sleep 10
    status
}

stop() {
    log_info "Stopping Wraith production stack..."
    docker compose -f "$COMPOSE_FILE" down
    log_info "Stack stopped"
}

restart() {
    stop
    start
}

status() {
    log_info "Service status:"
    docker compose -f "$COMPOSE_FILE" ps
    echo ""
    log_info "Health checks:"
    echo "  Backend:  $(curl -s -o /dev/null -w '%{http_code}' http://localhost:8000/health 2>/dev/null || echo 'N/A')"
    echo "  Frontend: $(curl -s -o /dev/null -w '%{http_code}' http://localhost:3000 2>/dev/null || echo 'N/A')"
    echo "  Grafana:  $(curl -s -o /dev/null -w '%{http_code}' http://localhost:3001 2>/dev/null || echo 'N/A')"
}

logs() {
    SERVICE="${2:-}"
    if [ -n "$SERVICE" ]; then
        docker compose -f "$COMPOSE_FILE" logs -f "$SERVICE"
    else
        docker compose -f "$COMPOSE_FILE" logs -f
    fi
}

build() {
    log_info "Building production images..."
    docker compose -f "$COMPOSE_FILE" build --no-cache
    log_info "Build complete"
}

case "${1:-}" in
    start)
        start
        ;;
    stop)
        stop
        ;;
    restart)
        restart
        ;;
    status)
        status
        ;;
    logs)
        logs "$@"
        ;;
    build)
        build
        ;;
    *)
        echo "Usage: $0 {start|stop|restart|status|logs|build}"
        echo ""
        echo "Commands:"
        echo "  start   - Start the production stack"
        echo "  stop    - Stop the production stack"
        echo "  restart - Restart the production stack"
        echo "  status  - Show service status and health"
        echo "  logs    - Show logs (optionally specify service: logs backend)"
        echo "  build   - Build production images"
        exit 1
        ;;
esac
