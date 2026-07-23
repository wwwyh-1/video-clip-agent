# Security Policy
## Important Security Reminders
### Never Commit
- `.env` file (contains API keys, secrets)
- Any API keys, tokens, passwords
- User original video assets
- Personal data or private information
- Authentication credentials
### Security Checklist
Before committing:
- [ ] `.env` is in `.gitignore`
- [ ] No hardcoded secrets or passwords
- [ ] No video/audio files committed
- [ ] No large model files committed
- [ ] `.env.example` only contains example values, no real secrets
## Reporting a Vulnerability
If you discover a security vulnerability, please **DO NOT** report it in a public Issue.
Please report privately:
1. Email the project maintainer
2. Describe the vulnerability in detail
3. Include reproduction steps
4. We will respond within 48 hours
## Security Best Practices
- Use environment variables for sensitive configuration
- Regularly update dependencies
- Run `pip audit` to check for known vulnerabilities
- Do not use DEBUG mode in production
