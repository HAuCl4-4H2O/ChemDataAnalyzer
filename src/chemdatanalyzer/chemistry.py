import math
from dataclasses import dataclass
from typing import Dict, List, Tuple

from .data import DataValidationError


@dataclass(frozen=True)
class Element:
    atomic_number: int
    symbol: str
    name: str
    atomic_weight: float
    period: int
    group: int

    @property
    def is_mass_number(self) -> bool:
        return (
            self.atomic_number in (43, 61, 84, 85, 86, 87, 88, 89)
            or self.atomic_number >= 93
        )


@dataclass(frozen=True)
class FormulaComponent:
    symbol: str
    name: str
    count: int
    atomic_weight: float

    @property
    def subtotal(self) -> float:
        return self.count * self.atomic_weight


@dataclass(frozen=True)
class MolarMass:
    formula: str
    molar_mass: float
    components: Tuple[FormulaComponent, ...]


ELEMENT_DATA = (
    ("H", "氢", 1.008, 1, 1),
    ("He", "氦", 4.0026, 1, 18),
    ("Li", "锂", 6.94, 2, 1),
    ("Be", "铍", 9.0122, 2, 2),
    ("B", "硼", 10.81, 2, 13),
    ("C", "碳", 12.011, 2, 14),
    ("N", "氮", 14.007, 2, 15),
    ("O", "氧", 15.999, 2, 16),
    ("F", "氟", 18.998, 2, 17),
    ("Ne", "氖", 20.180, 2, 18),
    ("Na", "钠", 22.990, 3, 1),
    ("Mg", "镁", 24.305, 3, 2),
    ("Al", "铝", 26.982, 3, 13),
    ("Si", "硅", 28.085, 3, 14),
    ("P", "磷", 30.974, 3, 15),
    ("S", "硫", 32.06, 3, 16),
    ("Cl", "氯", 35.45, 3, 17),
    ("Ar", "氩", 39.948, 3, 18),
    ("K", "钾", 39.098, 4, 1),
    ("Ca", "钙", 40.078, 4, 2),
    ("Sc", "钪", 44.956, 4, 3),
    ("Ti", "钛", 47.867, 4, 4),
    ("V", "钒", 50.942, 4, 5),
    ("Cr", "铬", 51.996, 4, 6),
    ("Mn", "锰", 54.938, 4, 7),
    ("Fe", "铁", 55.845, 4, 8),
    ("Co", "钴", 58.933, 4, 9),
    ("Ni", "镍", 58.693, 4, 10),
    ("Cu", "铜", 63.546, 4, 11),
    ("Zn", "锌", 65.38, 4, 12),
    ("Ga", "镓", 69.723, 4, 13),
    ("Ge", "锗", 72.630, 4, 14),
    ("As", "砷", 74.922, 4, 15),
    ("Se", "硒", 78.971, 4, 16),
    ("Br", "溴", 79.904, 4, 17),
    ("Kr", "氪", 83.798, 4, 18),
    ("Rb", "铷", 85.468, 5, 1),
    ("Sr", "锶", 87.62, 5, 2),
    ("Y", "钇", 88.906, 5, 3),
    ("Zr", "锆", 91.224, 5, 4),
    ("Nb", "铌", 92.906, 5, 5),
    ("Mo", "钼", 95.95, 5, 6),
    ("Tc", "锝", 98.0, 5, 7),
    ("Ru", "钌", 101.07, 5, 8),
    ("Rh", "铑", 102.91, 5, 9),
    ("Pd", "钯", 106.42, 5, 10),
    ("Ag", "银", 107.87, 5, 11),
    ("Cd", "镉", 112.41, 5, 12),
    ("In", "铟", 114.82, 5, 13),
    ("Sn", "锡", 118.71, 5, 14),
    ("Sb", "锑", 121.76, 5, 15),
    ("Te", "碲", 127.60, 5, 16),
    ("I", "碘", 126.90, 5, 17),
    ("Xe", "氙", 131.29, 5, 18),
    ("Cs", "铯", 132.91, 6, 1),
    ("Ba", "钡", 137.33, 6, 2),
    ("La", "镧", 138.91, 6, 0),
    ("Ce", "铈", 140.12, 6, 0),
    ("Pr", "镨", 140.91, 6, 0),
    ("Nd", "钕", 144.24, 6, 0),
    ("Pm", "钷", 145.0, 6, 0),
    ("Sm", "钐", 150.36, 6, 0),
    ("Eu", "铕", 151.96, 6, 0),
    ("Gd", "钆", 157.25, 6, 0),
    ("Tb", "铽", 158.93, 6, 0),
    ("Dy", "镝", 162.50, 6, 0),
    ("Ho", "钬", 164.93, 6, 0),
    ("Er", "铒", 167.26, 6, 0),
    ("Tm", "铥", 168.93, 6, 0),
    ("Yb", "镱", 173.05, 6, 0),
    ("Lu", "镥", 174.97, 6, 0),
    ("Hf", "铪", 178.49, 6, 4),
    ("Ta", "钽", 180.95, 6, 5),
    ("W", "钨", 183.84, 6, 6),
    ("Re", "铼", 186.21, 6, 7),
    ("Os", "锇", 190.23, 6, 8),
    ("Ir", "铱", 192.22, 6, 9),
    ("Pt", "铂", 195.08, 6, 10),
    ("Au", "金", 196.97, 6, 11),
    ("Hg", "汞", 200.59, 6, 12),
    ("Tl", "铊", 204.38, 6, 13),
    ("Pb", "铅", 207.2, 6, 14),
    ("Bi", "铋", 208.98, 6, 15),
    ("Po", "钋", 209.0, 6, 16),
    ("At", "砹", 210.0, 6, 17),
    ("Rn", "氡", 222.0, 6, 18),
    ("Fr", "钫", 223.0, 7, 1),
    ("Ra", "镭", 226.0, 7, 2),
    ("Ac", "锕", 227.0, 7, 0),
    ("Th", "钍", 232.04, 7, 0),
    ("Pa", "镤", 231.04, 7, 0),
    ("U", "铀", 238.03, 7, 0),
    ("Np", "镎", 237.0, 7, 0),
    ("Pu", "钚", 244.0, 7, 0),
    ("Am", "镅", 243.0, 7, 0),
    ("Cm", "锔", 247.0, 7, 0),
    ("Bk", "锫", 247.0, 7, 0),
    ("Cf", "锎", 251.0, 7, 0),
    ("Es", "锿", 252.0, 7, 0),
    ("Fm", "镄", 257.0, 7, 0),
    ("Md", "钔", 258.0, 7, 0),
    ("No", "锘", 259.0, 7, 0),
    ("Lr", "铹", 266.0, 7, 0),
    ("Rf", "鑪", 267.0, 7, 4),
    ("Db", "𬬭", 268.0, 7, 5),
    ("Sg", "𬭳", 269.0, 7, 6),
    ("Bh", "𬭛", 270.0, 7, 7),
    ("Hs", "𬭶", 269.0, 7, 8),
    ("Mt", "鿏", 278.0, 7, 9),
    ("Ds", "鿔", 281.0, 7, 10),
    ("Rg", "𬬻", 282.0, 7, 11),
    ("Cn", "鿔", 285.0, 7, 12),
    ("Nh", "鉨", 286.0, 7, 13),
    ("Fl", "鈇", 289.0, 7, 14),
    ("Mc", "镆", 290.0, 7, 15),
    ("Lv", "鉝", 293.0, 7, 16),
    ("Ts", "鿬", 294.0, 7, 17),
    ("Og", "鿫", 294.0, 7, 18),
)

ELEMENTS = tuple(
    Element(atomic_number, *data)
    for atomic_number, data in enumerate(ELEMENT_DATA, start=1)
)
ELEMENTS_BY_SYMBOL = {element.symbol: element for element in ELEMENTS}
_SUBSCRIPT_DIGITS = str.maketrans("₀₁₂₃₄₅₆₇₈₉", "0123456789")
_MATCHING_BRACKETS = {"(": ")", "[": "]", "{": "}"}
_MAX_FORMULA_LENGTH = 120
_MAX_COUNT = 100000


def _read_count(text: str, position: int) -> Tuple[int, int]:
    start = position
    while position < len(text) and text[position].isdigit():
        position += 1
    if start == position:
        return 1, position
    count = int(text[start:position])
    if count < 1 or count > _MAX_COUNT:
        raise DataValidationError(
            f"化学式中的元素或基团个数必须为 1–{_MAX_COUNT} 的整数"
        )
    return count, position


def _merge_counts(
    destination: Dict[str, int], source: Dict[str, int], multiplier: int = 1
) -> None:
    for symbol, count in source.items():
        destination[symbol] = destination.get(symbol, 0) + count * multiplier


def _parse_sequence(
    text: str, position: int, closing_bracket: str = ""
) -> Tuple[Dict[str, int], int]:
    composition: Dict[str, int] = {}
    while position < len(text):
        character = text[position]
        if closing_bracket and character == closing_bracket:
            return composition, position + 1
        if character in ")]}":
            raise DataValidationError("化学式中的括号不匹配")
        if character in _MATCHING_BRACKETS:
            inner, position = _parse_sequence(
                text, position + 1, _MATCHING_BRACKETS[character]
            )
            count, position = _read_count(text, position)
            _merge_counts(composition, inner, count)
            continue
        if character.isascii() and character.isupper():
            symbol = character
            position += 1
            if (
                position < len(text)
                and text[position].isascii()
                and text[position].islower()
            ):
                symbol += text[position]
                position += 1
            if symbol not in ELEMENTS_BY_SYMBOL:
                raise DataValidationError(f"化学式包含未知元素符号 {symbol}")
            count, position = _read_count(text, position)
            composition[symbol] = composition.get(symbol, 0) + count
            continue
        raise DataValidationError(f"化学式在位置 {position + 1} 附近存在无法识别的字符")
    if closing_bracket:
        raise DataValidationError("化学式中的括号不匹配")
    return composition, position


def _parse_segment(segment: str, allow_multiplier: bool) -> Dict[str, int]:
    if not segment:
        raise DataValidationError("化学式中不能有空白的水合物分段")
    position = 0
    multiplier = 1
    if segment[0].isdigit():
        if not allow_multiplier:
            raise DataValidationError("主体化学式不能以数字开头；结晶水个数请写在 · 之后")
        multiplier, position = _read_count(segment, 0)
        if position == len(segment):
            raise DataValidationError("水合物系数后必须填写化学式")
    composition, position = _parse_sequence(segment, position)
    if position != len(segment):
        raise DataValidationError("化学式分段未能完整解析")
    return {symbol: count * multiplier for symbol, count in composition.items()}


def calculate_molar_mass(formula: str) -> MolarMass:
    if not isinstance(formula, str):
        raise DataValidationError("化学式必须是字符串")
    if len(formula.strip()) > _MAX_FORMULA_LENGTH:
        raise DataValidationError(f"化学式最多支持 {_MAX_FORMULA_LENGTH} 个字符")
    normalized = "".join(formula.strip().split()).translate(_SUBSCRIPT_DIGITS)
    normalized = normalized.replace("（", "(").replace("）", ")")
    for dot in ("•", "∙", "⋅", "*", "."):
        normalized = normalized.replace(dot, "·")
    if not normalized:
        raise DataValidationError("请输入化学式")

    composition: Dict[str, int] = {}
    segments = normalized.split("·")
    for index, segment in enumerate(segments):
        _merge_counts(composition, _parse_segment(segment, allow_multiplier=index > 0))

    components = []
    for symbol, count in composition.items():
        element = ELEMENTS_BY_SYMBOL[symbol]
        components.append(
            FormulaComponent(symbol, element.name, count, element.atomic_weight)
        )
    molar_mass = math.fsum(component.subtotal for component in components)
    if not math.isfinite(molar_mass):
        raise DataValidationError("化学式摩尔质量超出有限数值范围")
    return MolarMass(normalized, molar_mass, tuple(components))
