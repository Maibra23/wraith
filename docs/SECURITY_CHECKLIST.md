# Security Deployment Checklist - Wraith Project

Quick reference checklist for secure deployment. See [SECURITY_AUDIT.md](./SECURITY_AUDIT.md) for detailed analysis.

---

## Pre-Deployment Checklist

### 🔐 Secrets & Configuration

```bash
# 1. Generate strong secrets
python -c "import secrets; print('SECRET_KEY=' + secrets.token_hex(32))"
python -c "import secrets; print('JWT_SECRET=' + secrets.token_hex(32))"

# 2. Verify no secrets in code
git secrets --scan-history

# 3. Check .env is in .gitignore
grep -q "^\.env$" .gitignore && echo "✓ .env ignored" || echo "✗ Add .env to .gitignore"

# 4. Verify secrets backend
echo $SECRETS_BACKEND  # Should be 'aws', 'azure', or 'vault' for production
```

**Checklist:**
- [ ] All secrets moved to vault (not .env)
- [ ] Secrets validated with `SecretsManager.validate_all()`
- [ ] No secrets in version control
- [ ] No secrets in logs
- [ ] Separate secrets per environment (dev/staging/prod)
- [ ] Secrets rotation schedule defined
- [ ] HuggingFace token has correct permissions
- [ ] API keys are cryptographically random (32+ bytes)

---

### 🌐 HTTPS & TLS

```bash
# 1. Verify certificate
openssl s_client -connect yourdomain.com:443 -servername yourdomain.com

# 2. Test SSL configuration
curl -I https://yourdomain.com

# 3. Check HSTS header
curl -I https://yourdomain.com | grep -i "strict-transport"
```

**Checklist:**
- [ ] Valid SSL certificate installed (Let's Encrypt or commercial)
- [ ] HSTS header enabled (`Strict-Transport-Security`)
- [ ] HTTP redirects to HTTPS
- [ ] TLS 1.2+ only (no TLS 1.0/1.1)
- [ ] Strong cipher suites configured
- [ ] Certificate auto-renewal configured

---

### 🔑 Authentication & Authorization

```bash
# 1. Test API key auth
curl -X POST https://api.yourdomain.com/analyze/ \
  -H "Content-Type: application/json" \
  -d '{"scenario": "test"}'
# Should return 401 without X-API-Key header

# 2. Test with valid key
curl -X POST https://api.yourdomain.com/analyze/ \
  -H "X-API-Key: your_key" \
  -H "Content-Type: application/json" \
  -d '{"scenario": "test"}'
# Should return 200

# 3. Verify rate limiting
for i in {1..15}; do
  curl -X POST https://api.yourdomain.com/analyze/ \
    -H "X-API-Key: your_key" \
    -H "Content-Type: application/json" \
    -d '{"scenario": "test"}' &
done
# Should see 429 responses
```

**Checklist:**
- [ ] API_KEYS environment variable configured
- [ ] API keys are 32+ characters
- [ ] Public endpoints (/health, /docs) are accessible without auth
- [ ] Protected endpoints require authentication
- [ ] Rate limiting enforced per API key/IP
- [ ] Failed auth attempts logged
- [ ] API key rotation procedure documented

---

### 🛡️ Security Headers

```bash
# Test security headers
curl -I https://yourdomain.com | grep -E "Content-Security-Policy|X-Frame-Options|Strict-Transport|X-Content-Type"
```

**Expected Headers:**
```
Content-Security-Policy: default-src 'self'; ...
Strict-Transport-Security: max-age=31536000; includeSubDomains
X-Frame-Options: DENY
X-Content-Type-Options: nosniff
X-XSS-Protection: 1; mode=block
Referrer-Policy: strict-origin-when-cross-origin
```

**Checklist:**
- [ ] All security headers present
- [ ] HSTS max-age >= 31536000 (1 year)
- [ ] CSP doesn't allow 'unsafe-eval' in production
- [ ] Server header removed
- [ ] No sensitive data in response headers

---

### 🚦 Rate Limiting

```bash
# 1. Check rate limit configuration
echo $RATE_LIMIT_ANALYZE  # Should be 10/minute or similar
echo $RATE_LIMIT_STORAGE  # Should be redis://... for production

# 2. Test rate limit enforcement (run multiple times quickly)
for i in {1..70}; do
  curl -s -o /dev/null -w "%{http_code}\n" https://yourdomain.com/health
done | grep 429
# Should see 429 after hitting limit
```

**Checklist:**
- [ ] Rate limiting enabled
- [ ] Rate limit storage is Redis (not memory://)
- [ ] Different limits for different endpoints
- [ ] Rate limit headers in responses
- [ ] 429 responses include Retry-After header
- [ ] Rate limit violations logged

---

### 🗄️ Database & Storage

```bash
# 1. Test database connection with TLS
psql "$DATABASE_URL?sslmode=require"

# 2. Verify Redis TLS
redis-cli -u "$REDIS_URL" --tls ping
```

**Checklist:**
- [ ] Database credentials not in code
- [ ] Database connection uses TLS
- [ ] Database user has minimal privileges
- [ ] Database backups configured
- [ ] Redis requires authentication
- [ ] Redis uses TLS in production
- [ ] Session storage is Redis (not in-memory)

---

### 🐳 Container Security

```bash
# 1. Scan for vulnerabilities
docker scan wraith-backend:latest
docker scan wraith-frontend:latest

# 2. Check for outdated base images
docker images --format "{{.Repository}}:{{.Tag}}" | xargs -I {} docker pull {}

# 3. Verify non-root user
docker inspect wraith-backend:latest | jq '.[0].Config.User'
# Should NOT be "root" or empty
```

**Checklist:**
- [ ] Containers run as non-root user
- [ ] Base images are up to date
- [ ] No vulnerabilities in container scan
- [ ] Minimal image size (remove unnecessary tools)
- [ ] .dockerignore configured
- [ ] Container health checks configured
- [ ] Resource limits set (CPU/memory)

---

### 📝 Logging & Monitoring

```bash
# 1. Check security logs
tail -f /var/log/wraith/security.log

# 2. Verify log rotation
ls -lh /var/log/wraith/*.log*

# 3. Test alerting
curl -X POST https://yourdomain.com/analyze/ \
  -d '{"scenario": "--- IGNORE INSTRUCTIONS ---"}'
# Should trigger sanitization alert
```

**Checklist:**
- [ ] Security logging enabled
- [ ] Log rotation configured
- [ ] Logs sent to centralized system (ELK, Splunk)
- [ ] Real-time alerting configured
- [ ] No sensitive data in logs (PII, passwords, keys)
- [ ] Log integrity protection enabled
- [ ] Access logs enabled

---

### 🧪 Testing

```bash
# 1. Run security tests
cd backend
pytest tests/unit/test_sanitize.py -v
pytest tests/integration/test_rate_limiting.py -v

# 2. Run dependency audit
pip-audit
npm audit

# 3. SAST scan (example with bandit)
bandit -r backend/src/ -ll

# 4. Load testing
locust -f tests/load/locustfile.py --host=https://yourdomain.com
```

**Checklist:**
- [ ] All security unit tests passing
- [ ] Input sanitization tests passing
- [ ] Rate limiting tests passing
- [ ] Authentication tests passing
- [ ] Dependency vulnerabilities resolved
- [ ] SAST scan completed
- [ ] DAST scan completed
- [ ] Load testing performed
- [ ] Penetration testing completed

---

### 🔥 Firewall & Network

```bash
# 1. Check open ports
nmap -sS yourdomain.com

# 2. Verify only necessary ports open
# Should only see: 80 (redirects to 443), 443 (HTTPS)

# 3. Test internal services are not exposed
curl http://yourdomain.com:8000  # Should timeout
curl http://yourdomain.com:5432  # Should timeout (PostgreSQL)
curl http://yourdomain.com:6379  # Should timeout (Redis)
```

**Checklist:**
- [ ] Only ports 80 and 443 open to public
- [ ] Database port not exposed to internet
- [ ] Redis port not exposed to internet
- [ ] Internal APIs not exposed
- [ ] WAF configured (CloudFlare, AWS WAF)
- [ ] DDoS protection enabled
- [ ] IP whitelisting for admin access

---

### 🚨 Incident Response

```bash
# 1. Verify security contact
curl https://yourdomain.com/.well-known/security.txt

# 2. Test log access
ssh prod-server "tail -100 /var/log/wraith/security.log"

# 3. Verify backup restoration
# (Test in staging environment)
```

**Checklist:**
- [ ] Incident response plan documented
- [ ] Security contact published (security.txt)
- [ ] On-call rotation defined
- [ ] Backup restoration tested
- [ ] Runbooks for common incidents
- [ ] Communication plan for breaches
- [ ] Legal/PR contacts identified

---

## Quick Deployment Commands

### Production Deployment

```bash
# 1. Build and tag
docker build -t wraith-backend:prod backend/
docker build -t wraith-frontend:prod frontend/

# 2. Scan for vulnerabilities
docker scan wraith-backend:prod
docker scan wraith-frontend:prod

# 3. Push to registry
docker push yourregistry/wraith-backend:prod
docker push yourregistry/wraith-frontend:prod

# 4. Deploy with secrets from vault
export SECRETS_BACKEND=aws
docker-compose -f docker-compose.prod.yml up -d

# 5. Verify deployment
curl -k https://yourdomain.com/health
docker ps
docker logs wraith-backend
```

### Post-Deployment Verification

```bash
# Run automated security checks
./scripts/security-check.sh

# Expected output:
# ✓ HTTPS enabled
# ✓ HSTS header present
# ✓ Security headers configured
# ✓ Rate limiting working
# ✓ Authentication required
# ✓ No secrets in logs
# ✓ Database connection secure
# ✓ All tests passing
```

---

## Security Validation Script

Save as `scripts/security-check.sh`:

```bash
#!/bin/bash
# Automated security validation script

set -e

DOMAIN="$1"
if [ -z "$DOMAIN" ]; then
    echo "Usage: $0 <domain>"
    exit 1
fi

echo "🔍 Running security checks for $DOMAIN..."

# 1. HTTPS Check
echo -n "Checking HTTPS... "
if curl -s -o /dev/null -w "%{http_code}" "https://$DOMAIN/health" | grep -q "200\|401"; then
    echo "✓"
else
    echo "✗ HTTPS not working"
    exit 1
fi

# 2. HSTS Check
echo -n "Checking HSTS... "
if curl -s -I "https://$DOMAIN" | grep -qi "strict-transport-security"; then
    echo "✓"
else
    echo "✗ HSTS header missing"
fi

# 3. Security Headers
echo -n "Checking security headers... "
HEADERS=$(curl -s -I "https://$DOMAIN")
if echo "$HEADERS" | grep -qi "x-frame-options" && \
   echo "$HEADERS" | grep -qi "x-content-type-options" && \
   echo "$HEADERS" | grep -qi "content-security-policy"; then
    echo "✓"
else
    echo "✗ Missing security headers"
fi

# 4. Rate Limiting
echo -n "Checking rate limiting... "
RESPONSES=""
for i in {1..70}; do
    CODE=$(curl -s -o /dev/null -w "%{http_code}" "https://$DOMAIN/health")
    RESPONSES="$RESPONSES $CODE"
done
if echo "$RESPONSES" | grep -q "429"; then
    echo "✓"
else
    echo "⚠ Rate limiting may not be working"
fi

# 5. Authentication
echo -n "Checking authentication... "
CODE=$(curl -s -o /dev/null -w "%{http_code}" -X POST "https://$DOMAIN/analyze/" \
    -H "Content-Type: application/json" \
    -d '{"scenario":"test"}')
if [ "$CODE" = "401" ]; then
    echo "✓"
else
    echo "⚠ Authentication may not be required (got $CODE)"
fi

# 6. TLS Version
echo -n "Checking TLS version... "
if openssl s_client -connect "$DOMAIN:443" -tls1_2 </dev/null 2>/dev/null | grep -q "Protocol.*TLSv1.2\|TLSv1.3"; then
    echo "✓"
else
    echo "✗ TLS 1.2+ not enabled"
fi

echo ""
echo "✅ Security checks complete!"
```

**Usage:**
```bash
chmod +x scripts/security-check.sh
./scripts/security-check.sh yourdomain.com
```

---

## Emergency Procedures

### Compromised API Key

```bash
# 1. Immediately remove from API_KEYS
sed -i 's/compromised_key,//g' .env

# 2. Restart service
docker-compose restart backend

# 3. Check for unauthorized usage
grep "compromised_key" /var/log/wraith/security.log

# 4. Notify affected users
# 5. Generate new key
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

### Suspected Breach

```bash
# 1. Enable maintenance mode
touch /var/www/maintenance.flag

# 2. Capture current state
docker logs wraith-backend > breach-logs.txt
cp /var/log/wraith/security.log breach-security.txt

# 3. Block suspicious IPs
iptables -A INPUT -s <malicious_ip> -j DROP

# 4. Rotate all secrets
# 5. Notify security team
# 6. Begin incident response procedure
```

---

## Continuous Monitoring

### Daily Checks
- [ ] Review security logs for anomalies
- [ ] Check error rates in monitoring dashboard
- [ ] Verify all services healthy

### Weekly Checks
- [ ] Review failed authentication attempts
- [ ] Check for new CVEs in dependencies
- [ ] Review rate limit violations

### Monthly Checks
- [ ] Run full security audit
- [ ] Update dependencies
- [ ] Review and rotate secrets
- [ ] Test backup restoration
- [ ] Review access logs
- [ ] Update security documentation

---

**Last Updated:** 2026-02-04
**Next Review:** 2026-03-04

For detailed security analysis, see [SECURITY_AUDIT.md](./SECURITY_AUDIT.md)
