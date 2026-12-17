import json
import threading
import unittest
import urllib.error
import urllib.request
from io import BytesIO

from openpyxl import load_workbook

from chemdatanalyzer.server import create_server


BASIC_PAYLOAD = {
    "measurements": [
        {"sampleId": "std_0", "sampleType": "standard", "concentration": "0", "response": "0.5"},
        {"sampleId": "std_1", "sampleType": "standard", "concentration": "1", "response": "2.5"},
        {"sampleId": "std_2", "sampleType": "standard", "concentration": "2", "response": "4.5"},
        {"sampleId": "sample_A", "sampleType": "unknown", "concentration": "", "response": "2.4"},
        {"sampleId": "sample_A", "sampleType": "unknown", "concentration": "", "response": "2.6"},
    ]
}


class ServerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = create_server(port=0)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base_url = f"http://127.0.0.1:{cls.server.server_address[1]}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.thread.join(timeout=5)
        cls.server.server_close()

    def request(self, path, payload=None, raw_body=None):
        headers = {}
        data = raw_body
        if payload is not None:
            data = json.dumps(payload).encode("utf-8")
        if data is not None:
            headers["Content-Type"] = "application/json"
        request = urllib.request.Request(
            self.base_url + path, data=data, headers=headers
        )
        try:
            with urllib.request.urlopen(request, timeout=20) as response:
                return response.status, response.headers, response.read()
        except urllib.error.HTTPError as error:
            return error.code, error.headers, error.read()

    def test_serves_application(self):
        status, headers, body = self.request("/")

        self.assertEqual(status, 200)
        self.assertIn("text/html", headers["Content-Type"])
        self.assertIn("ChemDataAnalyzer", body.decode("utf-8"))

    def test_analyze_uses_python_calculation(self):
        status, _, body = self.request("/api/analyze", BASIC_PAYLOAD)
        analysis = json.loads(body)

        self.assertEqual(status, 200)
        self.assertEqual(analysis["curve"]["pointCount"], 3)
        self.assertAlmostEqual(analysis["curve"]["slope"], 2.0)
        self.assertAlmostEqual(analysis["curve"]["intercept"], 0.5)
        self.assertEqual(len(analysis["curve"]["standards"]), 3)
        self.assertEqual(len(analysis["summaries"]), 4)
        self.assertEqual(len(analysis["results"]), 1)
        result = analysis["results"][0]
        self.assertEqual(result["sampleId"], "sample_A")
        self.assertAlmostEqual(result["concentration"], 1.0)
        self.assertAlmostEqual(result["concentrationUncertainty"], 0.05)
        self.assertEqual(len(result["budget"]), 4)

    def test_invalid_measurement_returns_422(self):
        payload = json.loads(json.dumps(BASIC_PAYLOAD))
        payload["measurements"][0]["response"] = "NaN"

        status, _, body = self.request("/api/analyze", payload)

        self.assertEqual(status, 422)
        self.assertIn("有限数值", json.loads(body)["error"])

    def test_malformed_json_returns_400(self):
        status, _, body = self.request(
            "/api/analyze", raw_body=b"{not-json"
        )

        self.assertEqual(status, 400)
        self.assertIn("JSON", json.loads(body)["error"])

    def test_export_returns_complete_xlsx(self):
        status, headers, body = self.request("/api/export", BASIC_PAYLOAD)

        self.assertEqual(status, 200)
        self.assertEqual(body[:4], b"PK\x03\x04")
        self.assertIn("spreadsheetml.sheet", headers["Content-Type"])
        self.assertEqual(
            headers["Content-Disposition"], 'attachment; filename="analysis.xlsx"'
        )
        workbook = load_workbook(BytesIO(body))
        self.assertEqual(
            workbook.sheetnames,
            ["Summary", "Calibration", "Results", "Uncertainty", "Plot"],
        )
        self.assertAlmostEqual(workbook["Results"]["E2"].value, 1.0)
        self.assertAlmostEqual(workbook["Results"]["F2"].value, 0.05)
        self.assertEqual(len(workbook["Plot"]._images), 1)
        workbook.close()


if __name__ == "__main__":
    unittest.main()
