#!/bin/bash
# =============================================================================
# SSL Certificate Generation Script for Wraith
# =============================================================================
# Usage: ./generate-ssl.sh [domain]
# Default domain: wraith.local
# =============================================================================

set -e

DOMAIN="${1:-wraith.local}"
SSL_DIR="$(dirname "$0")/../nginx/ssl"

mkdir -p "$SSL_DIR"

echo "Generating self-signed SSL certificate for: $DOMAIN"

# Generate private key
openssl genrsa -out "$SSL_DIR/privkey.pem" 2048

# Generate certificate signing request
openssl req -new -key "$SSL_DIR/privkey.pem" \
    -out "$SSL_DIR/csr.pem" \
    -subj "/C=US/ST=State/L=City/O=Wraith/OU=Development/CN=$DOMAIN"

# Generate self-signed certificate (valid for 365 days)
openssl x509 -req -days 365 \
    -in "$SSL_DIR/csr.pem" \
    -signkey "$SSL_DIR/privkey.pem" \
    -out "$SSL_DIR/fullchain.pem" \
    -extfile <(printf "subjectAltName=DNS:$DOMAIN,DNS:api.$DOMAIN,DNS:grafana.$DOMAIN,DNS:localhost")

# Clean up CSR
rm "$SSL_DIR/csr.pem"

# Set permissions
chmod 600 "$SSL_DIR/privkey.pem"
chmod 644 "$SSL_DIR/fullchain.pem"

echo ""
echo "SSL certificates generated successfully!"
echo "  Certificate: $SSL_DIR/fullchain.pem"
echo "  Private Key: $SSL_DIR/privkey.pem"
echo ""
echo "For production, replace with certificates from Let's Encrypt or your CA."
echo ""
echo "To trust locally (macOS):"
echo "  sudo security add-trusted-cert -d -r trustRoot -k /Library/Keychains/System.keychain $SSL_DIR/fullchain.pem"
echo ""
echo "To trust locally (Linux):"
echo "  sudo cp $SSL_DIR/fullchain.pem /usr/local/share/ca-certificates/$DOMAIN.crt"
echo "  sudo update-ca-certificates"
