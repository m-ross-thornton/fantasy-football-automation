# Yahoo Fantasy API Authentication Troubleshooting

## Common Issues and Solutions

### Issue 1: OAuth file not found
**Symptoms:** Error messages about `oauth2.json` not being found

**Solution:**
1. Ensure `oauth2.json` exists in `/Users/ross/Projects/ff_project/`
2. Check the file has correct permissions (readable)
3. Verify the file contains valid JSON with required fields

### Issue 2: Token expired
**Symptoms:** Authentication errors, 401 responses from Yahoo API

**Solution:**
1. The OAuth library should auto-refresh tokens
2. If persistent, delete `oauth2.json` and re-authenticate
3. Check that `refresh_token` field exists in the OAuth file

### Issue 3: Claude Desktop can't access files
**Symptoms:** Works in terminal but fails in Claude Desktop

**Solution:**
1. Ensure Claude Desktop has correct working directory
2. Check MCP config has `"cwd": "/Users/ross/Projects/ff_project"`
3. Use absolute paths in OAuth file configuration

### Issue 4: No leagues found for 2025
**Symptoms:** Authentication succeeds but no leagues returned

**Solution:**
1. Check if you have any 2025 fantasy leagues in Yahoo
2. Verify the year parameter in league_ids() call
3. Try different years or create a 2025 league

## MCP Configuration Checklist

Verify your Claude Desktop config (`~/.config/claude/config.json`):

```json
{
  "mcpServers": {
    "Yahoo Fantasy Football": {
      "command": "/Users/ross/Projects/ff_project/.venv/bin/python",
      "args": ["/Users/ross/Projects/ff_project/ff_mcp_server.py"],
      "cwd": "/Users/ross/Projects/ff_project",
      "env": {
        "PYTHONPATH": "/Users/ross/Projects/ff_project"
      }
    }
  }
}
```

## Debugging Steps

1. **Test authentication manually:**
   ```bash
   cd /Users/ross/Projects/ff_project
   python test_authentication.py
   ```

2. **Check MCP server logs:**
   ```bash
   tail -f ~/Library/Logs/Claude/mcp-server-Yahoo\ Fantasy\ Football.log
   ```

3. **Use the status tool in Claude:**
   Call the `status` tool to see authentication state and file access

4. **Verify OAuth file:**
   ```bash
   ls -la oauth2.json
   cat oauth2.json | jq .  # Pretty print JSON
   ```

## Required OAuth Fields

Your `oauth2.json` should contain:
- `access_token`: Current access token
- `refresh_token`: Token for refreshing access
- `consumer_key`: Yahoo app consumer key
- `consumer_secret`: Yahoo app consumer secret
- `token_time`: Timestamp of token creation
- `token_type`: Should be "bearer"

## Getting New OAuth Credentials

If you need to re-authenticate:

1. Go to [Yahoo Developer Console](https://developer.yahoo.com/)
2. Create or access your app
3. Use the Yahoo Fantasy API documentation to get new tokens
4. Replace the `oauth2.json` file with new credentials