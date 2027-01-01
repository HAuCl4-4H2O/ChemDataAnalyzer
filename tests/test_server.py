import json
import math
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
REPEAT_PAYLOAD = {
    "mode": "repeat",
    "method": "direct",
    "measurements": [
        {"sampleId": "sample_A", "value": "10"},
        {"sampleId": "sample_A", "value": "12"},
        {"sampleId": "sample_A", "value": "14"},
    ],
    "titration": {
        "analyte_volume": "25",
        "titrant_concentration": "0.2",
        "analyte_coefficient": "1",
        "titrant_coefficient": "2",
    },
}
SOLID_PAYLOAD = {
    "mode": "repeat",
    "method": "solid",
    "measurements": [
        {"sampleId": "sample_A", "value": "10", "mass": "0.2"},
        {"sampleId": "sample_A", "value": "12", "mass": "0.2"},
        {"sampleId": "sample_A", "value": "14", "mass": "0.2"},
    ],
    "titration": {
        "chemical_formula": "Na₂CO₃",
        "molar_mass": "",
        "titrant_concentration": "0.1",
        "analyte_coefficient": "1",
        "titrant_coefficient": "2",
    },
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
        payload = json.loads(json.dumps(BASIC_PAYLOAD))
        payload["plot"] = {
            "title": "Fe²⁺浓度-吸光度工作曲线",
            "titlePosition": "bottom",
            "showUnknowns": True,
            "xLabel": "c(Fe²⁺)",
            "xUnit": "mg·mL⁻¹",
            "yLabel": "吸光度 A",
            "yUnit": "",
        }
        status, headers, body = self.request("/api/export", payload)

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

    def test_invalid_plot_options_return_422(self):
        payload = json.loads(json.dumps(BASIC_PAYLOAD))
        payload["plot"] = {"titlePosition": "middle"}

        status, _, body = self.request("/api/export", payload)

        self.assertEqual(status, 422)
        self.assertIn("titlePosition", json.loads(body)["error"])

    def test_repeat_analyze_direct_titration(self):
        status, _, body = self.request("/api/analyze", REPEAT_PAYLOAD)
        analysis = json.loads(body)

        self.assertEqual(status, 200)
        self.assertEqual(analysis["method"], "direct")
        self.assertEqual(analysis["measurementUnit"], "mL")
        self.assertEqual(analysis["resultUnit"], "mol/L")
        self.assertAlmostEqual(analysis["summaries"][0]["mean"], 12.0)
        self.assertAlmostEqual(analysis["results"][0]["mean"], 0.048)
        self.assertAlmostEqual(
            analysis["results"][0]["meanUncertainty"],
            0.004 * 2.0 / math.sqrt(3.0),
        )
        self.assertEqual(len(analysis["measurements"]), 3)

    def test_repeat_analyze_back_titration(self):
        payload = json.loads(json.dumps(REPEAT_PAYLOAD))
        payload["method"] = "back"
        payload["titration"].update(
            {
                "titrant_concentration": "0.1",
                "excess_concentration": "0.1",
                "excess_volume": "50",
                "excess_primary_coefficient": "2",
                "excess_back_coefficient": "1",
                "titrant_coefficient": "1",
            }
        )

        status, _, body = self.request("/api/analyze", payload)
        analysis = json.loads(body)

        self.assertEqual(status, 200)
        self.assertEqual(analysis["method"], "back")
        self.assertAlmostEqual(analysis["results"][0]["mean"], 0.076)
        self.assertAlmostEqual(analysis["results"][0]["stddev"], 0.004)
        self.assertAlmostEqual(
            analysis["results"][0]["meanUncertainty"], 0.004 / math.sqrt(3.0)
        )

    def test_repeat_ignores_irrelevant_hidden_titration_fields(self):
        payload = json.loads(json.dumps(REPEAT_PAYLOAD))
        payload["titration"]["excess_concentration"] = ""

        status, _, body = self.request("/api/analyze", payload)

        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body)["method"], "direct")

    def test_repeat_export_returns_traceable_xlsx(self):
        status, headers, body = self.request("/api/export", REPEAT_PAYLOAD)

        self.assertEqual(status, 200)
        self.assertEqual(body[:4], b"PK\x03\x04")
        self.assertEqual(
            headers["Content-Disposition"],
            'attachment; filename="repetition_analysis.xlsx"',
        )
        workbook = load_workbook(BytesIO(body), data_only=True)
        self.assertEqual(
            workbook.sheetnames, ["Measurements", "Summary", "Results", "Settings"]
        )
        self.assertEqual(workbook.active.title, "Results")
        self.assertAlmostEqual(workbook["Measurements"]["E2"].value, 0.04)
        self.assertAlmostEqual(workbook["Results"]["C2"].value, 0.048)
        self.assertEqual(workbook["Results"]["H2"].value, "mol/L")
        self.assertIn("±", workbook["Results"]["I2"].value)
        workbook.close()

    def test_molar_mass_and_periodic_table_endpoints(self):
        status, _, body = self.request("/api/elements")
        elements = json.loads(body)["elements"]
        self.assertEqual(status, 200)
        self.assertEqual(len(elements), 118)
        self.assertEqual(elements[0]["symbol"], "H")

        status, _, body = self.request(
            "/api/molar-mass", {"formula": "CuSO₄·5H₂O"}
        )
        result = json.loads(body)
        self.assertEqual(status, 200)
        self.assertEqual(result["formula"], "CuSO4·5H2O")
        self.assertAlmostEqual(result["molarMass"], 249.677)
        self.assertEqual(len(result["components"]), 4)

        status, _, body = self.request("/api/molar-mass", {"formula": "Xx2"})
        self.assertEqual(status, 422)
        self.assertIn("未知元素", json.loads(body)["error"])

    def test_repeat_analyze_solid_assay(self):
        status, _, body = self.request("/api/analyze", SOLID_PAYLOAD)
        analysis = json.loads(body)

        self.assertEqual(status, 200)
        self.assertEqual(analysis["method"], "solid")
        self.assertEqual(analysis["chemicalFormula"], "Na2CO3")
        self.assertEqual(analysis["resultUnit"], "%")
        self.assertAlmostEqual(analysis["parameters"]["molar_mass"], 105.988)
        self.assertAlmostEqual(analysis["results"][0]["mean"], 31.7964)
        self.assertEqual(analysis["measurements"][0]["mass"], 0.2)

    def test_repeat_standardization_analysis_and_export(self):
        payload = json.loads(json.dumps(SOLID_PAYLOAD))
        payload["method"] = "standardize"
        for measurement in payload["measurements"]:
            measurement["value"] = "20"
            measurement["mass"] = "0.105988"
        payload["titration"]["titrant_concentration"] = ""

        status, _, body = self.request("/api/analyze", payload)
        analysis = json.loads(body)

        self.assertEqual(status, 200)
        self.assertEqual(analysis["method"], "standardize")
        self.assertEqual(analysis["resultUnit"], "mol/L")
        self.assertAlmostEqual(analysis["results"][0]["mean"], 0.1)
        self.assertAlmostEqual(analysis["parameters"]["molar_mass"], 105.988)
        self.assertNotIn("titrant_concentration", analysis["parameters"])

        status, _, body = self.request("/api/export", payload)
        self.assertEqual(status, 200)
        workbook = load_workbook(BytesIO(body), data_only=True)
        self.assertAlmostEqual(workbook["Results"]["C2"].value, 0.1)
        settings = list(workbook["Settings"].values)
        formula_row = next(row for row in settings if row[0] == "formula")
        self.assertEqual(
            formula_row[1], "c(T) = (b/a) * m(S) * 1000 / (M(S) * V(T))"
        )
        workbook.close()

    def test_solid_export_records_mass_formula_and_molar_mass(self):
        status, _, body = self.request("/api/export", SOLID_PAYLOAD)

        self.assertEqual(status, 200)
        workbook = load_workbook(BytesIO(body), data_only=True)
        self.assertAlmostEqual(workbook["Measurements"]["G2"].value, 0.2)
        self.assertEqual(workbook["Measurements"]["H2"].value, "g")
        self.assertAlmostEqual(workbook["Results"]["C2"].value, 31.7964)
        self.assertEqual(workbook["Results"]["H2"].value, "%")
        settings = list(workbook["Settings"].values)
        formula_row = next(row for row in settings if row[0] == "chemical_formula")
        self.assertEqual(formula_row[1], "Na2CO3")
        molar_mass_row = next(row for row in settings if row[0] == "molar_mass")
        self.assertAlmostEqual(molar_mass_row[1], 105.988)
        self.assertEqual(molar_mass_row[2], "g/mol")
        workbook.close()


if __name__ == "__main__":
    unittest.main()
