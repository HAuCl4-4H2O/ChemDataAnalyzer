import unittest

from chemdatanalyzer.chemistry import ELEMENTS, calculate_molar_mass
from chemdatanalyzer.data import DataValidationError


class ChemistryTests(unittest.TestCase):
    def test_periodic_table_contains_118_elements(self):
        self.assertEqual(len(ELEMENTS), 118)
        self.assertEqual(ELEMENTS[0].symbol, "H")
        self.assertEqual(ELEMENTS[-1].symbol, "Og")
        self.assertEqual(ELEMENTS[24].name, "锰")

    def test_calculates_common_primary_standard_molar_masses(self):
        cases = {
            "H2O": 18.015,
            "Na2CO3": 105.988,
            "Na2CO3·10H2O": 286.138,
            "K2Cr2O7": 294.181,
            "H2C2O4·2H2O": 126.064,
            "Na2B4O7·10H2O": 381.363,
        }
        for formula, expected in cases.items():
            with self.subTest(formula=formula):
                self.assertAlmostEqual(
                    calculate_molar_mass(formula).molar_mass, expected
                )

    def test_supports_parentheses_brackets_and_unicode_hydrates(self):
        self.assertAlmostEqual(
            calculate_molar_mass("Ca3(PO4)2").molar_mass, 310.174
        )
        self.assertAlmostEqual(
            calculate_molar_mass("K4[Fe(CN)6]").molar_mass, 368.345
        )
        result = calculate_molar_mass("CuSO₄•5H₂O")
        self.assertEqual(result.formula, "CuSO4·5H2O")
        self.assertAlmostEqual(result.molar_mass, 249.677)
        copper = next(item for item in result.components if item.symbol == "Cu")
        oxygen = next(item for item in result.components if item.symbol == "O")
        self.assertEqual(copper.count, 1)
        self.assertEqual(oxygen.count, 9)

    def test_rejects_invalid_formulas(self):
        invalid = ("", "2NaCl", "Xx2", "Na0", "Ca(OH", "Na2CO3·", "Na2CO3··H2O")
        for formula in invalid:
            with self.subTest(formula=formula):
                with self.assertRaises(DataValidationError):
                    calculate_molar_mass(formula)


if __name__ == "__main__":
    unittest.main()
