import unittest
from fastapi.testclient import TestClient
from app.main import app, EMAIL, compute_challenge_hash

class TestMCPServer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client_cm = TestClient(app)
        cls.client = cls.client_cm.__enter__()

    @classmethod
    def tearDownClass(cls):
        cls.client_cm.__exit__(None, None, None)

    def test_01_health_check(self):
        res = self.client.get("/")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json(), {"status": "online"})

    def test_02_initialize(self):
        payload = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "test-client", "version": "1.0.0"}
            }
        }
        res = self.client.post("/mcp", json=payload)
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data.get("jsonrpc"), "2.0")
        self.assertEqual(data.get("id"), 1)
        result = data.get("result", {})
        self.assertIn("capabilities", result)
        self.assertIn("serverInfo", result)
        self.assertEqual(result["serverInfo"]["name"], "exam-mcp-server")

    def test_03_notifications_initialized(self):
        payload = {
            "jsonrpc": "2.0",
            "method": "notifications/initialized"
        }
        res = self.client.post("/mcp", json=payload)
        self.assertIn(res.status_code, [200, 202])

    def test_04_tools_list(self):
        payload = {
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/list",
            "params": {}
        }
        res = self.client.post("/mcp", json=payload)
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data.get("jsonrpc"), "2.0")
        self.assertEqual(data.get("id"), 2)
        tools = data.get("result", {}).get("tools", [])
        self.assertEqual(len(tools), 1)
        tool = tools[0]
        self.assertEqual(tool.get("name"), "solve_challenge")
        self.assertEqual(tool.get("description"), "Solve exam challenge")
        self.assertEqual(tool.get("inputSchema"), {"type": "object", "properties": {}, "required": []})

    def test_05_five_tool_calls_with_different_headers(self):
        challenges = [
            "exam_challenge_alpha_101",
            "exam_challenge_beta_202",
            "exam_challenge_gamma_303",
            "exam_challenge_delta_404",
            "exam_challenge_epsilon_505"
        ]

        for i, ch in enumerate(challenges, start=3):
            headers = {
                "X-Exam-Challenge": ch,
                "X-Exam-Timestamp": "1700000000",
                "X-Exam-Signature": "dummy_sig"
            }
            payload = {
                "jsonrpc": "2.0",
                "id": i,
                "method": "tools/call",
                "params": {
                    "name": "solve_challenge",
                    "arguments": {}
                }
            }
            res = self.client.post("/mcp", json=payload, headers=headers)
            self.assertEqual(res.status_code, 200)
            data = res.json()
            self.assertEqual(data.get("jsonrpc"), "2.0")
            self.assertEqual(data.get("id"), i)

            content = data.get("result", {}).get("content", [])
            self.assertEqual(len(content), 1)
            self.assertEqual(content[0].get("type"), "text")

            expected_hash = compute_challenge_hash(ch)
            actual_hash = content[0].get("text")
            self.assertEqual(actual_hash, expected_hash)
            self.assertEqual(len(actual_hash), 16)

    def test_06_tool_call_case_insensitive_header(self):
        ch = "lowercase_header_challenge"
        headers = {
            "x-exam-challenge": ch
        }
        payload = {
            "jsonrpc": "2.0",
            "id": 10,
            "method": "tools/call",
            "params": {
                "name": "solve_challenge",
                "arguments": {}
            }
        }
        res = self.client.post("/mcp", json=payload, headers=headers)
        self.assertEqual(res.status_code, 200)
        data = res.json()
        expected_hash = compute_challenge_hash(ch)
        actual_hash = data["result"]["content"][0]["text"]
        self.assertEqual(actual_hash, expected_hash)

if __name__ == "__main__":
    unittest.main()
