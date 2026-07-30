# Public HTTPS MCP Server (TDS GA5 Q6)

A Model Context Protocol (MCP) server implementing `solve_challenge` tool over HTTP and SSE transports.

## Email
`23f2004519@ds.study.iitm.ac.in`

## Endpoints

- `GET /`: Health check (`{"status": "online"}`)
- `POST /mcp`: MCP JSON-RPC 2.0 endpoint (`initialize`, `notifications/initialized`, `tools/list`, `tools/call`)
- `GET /mcp` / `GET /sse`: MCP Server-Sent Events stream

## Tool: `solve_challenge`

Input: Empty JSON object (`{}`)
Headers expected: `X-Exam-Challenge`, `X-Exam-Timestamp`, `X-Exam-Signature`
Output format:
```json
{
  "content": [
    {
      "type": "text",
      "text": "<16-char-hex-hash>"
    }
  ]
}
```

## Local Development

```bash
pip install -r requirements.txt
python main.py
```

## Running Tests

```bash
python3 -m unittest discover -s tests
```
