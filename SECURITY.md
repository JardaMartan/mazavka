# Security Guidelines

## Sensitive Data Protection

This project handles sensitive data including Webex tokens and OAuth credentials. Please follow these guidelines:

### Environment Variables
- **Never commit `.env` files** - They are in `.gitignore` for a reason
- Always use `.env.example` as a template
- Rotate credentials regularly if exposed
- Use strong, unique values for `WEBEX_CLIENT_SECRET`

### Token Storage
- Access tokens and refresh tokens are stored in `data/tokens.json`
- **Never commit** this file - It is in `.gitignore`
- File permissions are restricted to owner only (0o600)
- Tokens are organized by `orgId` for multi-tenant support
- Regular backups should be encrypted and stored securely

### Logging
- Sensitive data (tokens, secrets) are **never logged**
- Error messages are sanitized to avoid exposing API responses
- Debug logs do not contain authentication headers or credentials
- Set `LOG_LEVEL=INFO` in production

### OAuth Security
- The OAuth server handles client secrets securely
- Authorization codes are exchanged for tokens immediately
- Refresh tokens are used to obtain new access tokens when expired
- Only necessary scopes are requested (principle of least privilege)

### Deployment (Docker/Docker Compose)
- `.env` and `data/tokens.json` are mounted as volumes from the host
- They are **not copied into the Docker image**
- Use environment variable substitution in `docker-compose.yml` if needed
- Run container with minimal privileges

### Best Practices
1. Use a secrets manager (e.g., Vault, AWS Secrets Manager) in production
2. Rotate tokens and credentials regularly
3. Monitor audit logs for unauthorized access attempts
4. Implement rate limiting on OAuth endpoints
5. Use HTTPS for all external communication
6. Restrict network access to the OAuth server (port 8080)

## Reporting Security Issues

If you discover a security vulnerability, please email the maintainers directly instead of using the issue tracker.
