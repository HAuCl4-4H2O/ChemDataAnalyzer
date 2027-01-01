const FORMULA_PRESETS = [
  ["Na2CO3", "无水碳酸钠"],
  ["Na2CO3·10H2O", "十水碳酸钠"],
  ["H2C2O4·2H2O", "二水合草酸"],
  ["K2Cr2O7", "重铬酸钾"],
  ["Na2B4O7·10H2O", "十水四硼酸钠"],
  ["CuSO4·5H2O", "五水硫酸铜"],
];
const HYDRATE_SHORTCUTS = ["·H2O", "·2H2O", "·5H2O", "·6H2O", "·7H2O", "·10H2O"];
const chemistryState = {
  elements: [],
  elementsLoading: false,
  mainTimer: null,
  mainRequest: 0,
  builderTimer: null,
  builderRequest: 0,
  previousFocus: null,
};

function formattedFormula(formula) {
  const fragment = document.createDocumentFragment();
  for (let index = 0; index < formula.length;) {
    const character = formula[index];
    if (/\d/.test(character)) {
      let end = index + 1;
      while (end < formula.length && /\d/.test(formula[end])) end += 1;
      if (index > 0 && /[A-Za-z)\]}]/.test(formula[index - 1])) {
        const subscript = document.createElement("sub");
        subscript.textContent = formula.slice(index, end);
        fragment.append(subscript);
        index = end;
        continue;
      }
    }
    fragment.append(character);
    index += 1;
  }
  return fragment;
}

async function resolveMolarMass(formula) {
  const response = await postToBackend("/api/molar-mass", { formula });
  if (!response.ok) throw await backendError(response);
  return response.json();
}

function setMainMolarMass(result, formula = "") {
  elements.molarMassValue.textContent = result ? `${formatNumber(result.molarMass)} g/mol` : "—";
  if (!result) {
    elements.formulaCalculationStatus.textContent = formula || "输入化学式后由 Python 计算摩尔质量。";
    elements.formulaCalculationStatus.classList.toggle("formula-error", Boolean(formula));
    return;
  }
  elements.formulaCalculationStatus.classList.remove("formula-error");
  elements.formulaCalculationStatus.replaceChildren();
  const composition = document.createElement("span");
  composition.textContent = result.components
    .map((item) => `${item.name}(${item.symbol}) × ${item.count}`)
    .join(" · ");
  elements.formulaCalculationStatus.append(composition);
}

function scheduleMainMolarMass({ immediate = false } = {}) {
  window.clearTimeout(chemistryState.mainTimer);
  const request = ++chemistryState.mainRequest;
  const solid = ["solid", "standardize"].includes(elements.repeatMethod.value);
  if (!solid) {
    setMainMolarMass(null);
    return;
  }
  const formula = elements.chemicalFormula.value.trim();
  if (!formula) {
    setMainMolarMass(null);
    return;
  }
  elements.formulaCalculationStatus.classList.remove("formula-error");
  elements.formulaCalculationStatus.textContent = "正在由 Python 核对化学式与摩尔质量…";
  chemistryState.mainTimer = window.setTimeout(async () => {
    try {
      const result = await resolveMolarMass(formula);
      if (request !== chemistryState.mainRequest || formula !== elements.chemicalFormula.value.trim()) return;
      setMainMolarMass(result);
    } catch (error) {
      if (request !== chemistryState.mainRequest) return;
      setMainMolarMass(null, error.message);
    }
  }, immediate ? 0 : 220);
}

function renderFormulaComponents(result) {
  const container = document.getElementById("formulaComponents");
  container.replaceChildren();
  result.components.forEach((item) => {
    const row = document.createElement("div");
    const name = document.createElement("span");
    name.textContent = `${item.name} ${item.symbol}`;
    const count = document.createElement("span");
    count.textContent = `× ${item.count}`;
    const mass = document.createElement("span");
    mass.textContent = `${formatNumber(item.subtotal)} g/mol`;
    row.append(name, count, mass);
    container.append(row);
  });
}

function setBuilderCalculation(result, message = "") {
  const output = document.getElementById("builderMolarMass");
  const status = document.getElementById("builderCalculationStatus");
  const components = document.getElementById("formulaComponents");
  output.replaceChildren();
  components.replaceChildren();
  status.classList.toggle("formula-error", Boolean(message) && message !== "正在计算…");
  if (!result) {
    output.textContent = "—";
    status.textContent = message || "输入或点击元素搭建化学式。";
    return;
  }
  const formula = document.createElement("span");
  formula.className = "builder-formula-preview";
  formula.append(formattedFormula(result.formula));
  const mass = document.createElement("strong");
  mass.textContent = `${formatNumber(result.molarMass)} g/mol`;
  output.append(formula, mass);
  status.textContent = "化学式有效；应用后仍由 Python 在分析和导出时重新计算。";
  renderFormulaComponents(result);
}

function scheduleBuilderMolarMass({ immediate = false } = {}) {
  window.clearTimeout(chemistryState.builderTimer);
  const request = ++chemistryState.builderRequest;
  const formula = document.getElementById("formulaBuilderInput").value.trim();
  if (!formula) {
    setBuilderCalculation(null);
    return;
  }
  setBuilderCalculation(null, "正在计算…");
  chemistryState.builderTimer = window.setTimeout(async () => {
    try {
      const result = await resolveMolarMass(formula);
      if (request !== chemistryState.builderRequest || formula !== document.getElementById("formulaBuilderInput").value.trim()) return;
      setBuilderCalculation(result);
    } catch (error) {
      if (request === chemistryState.builderRequest) setBuilderCalculation(null, error.message);
    }
  }, immediate ? 0 : 180);
}

function renderPeriodicTable() {
  const grid = document.getElementById("periodicTableGrid");
  grid.classList.remove("periodic-table-status");
  grid.replaceChildren();
  chemistryState.elements.forEach((element) => {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "element-cell";
    button.dataset.elementSymbol = element.symbol;
    button.style.gridColumn = element.group || 3 + chemistryState.elements
      .filter((item) => item.period === element.period && item.group === 0)
      .indexOf(element);
    button.style.gridRow = element.group ? element.period : element.period === 6 ? 9 : 10;
    const weight = element.isMassNumber ? `[${formatNumber(element.atomicWeight)}]` : formatNumber(element.atomicWeight);
    button.title = `${element.atomicNumber} ${element.name} ${element.symbol}；${element.isMassNumber ? "质量数" : "相对原子质量"} ${weight}。点击按当前个数添加。`;
    button.setAttribute("aria-label", `添加${element.name} ${element.symbol}，原子序数 ${element.atomicNumber}`);
    const number = document.createElement("span");
    number.className = "element-number";
    number.textContent = element.atomicNumber;
    const symbol = document.createElement("strong");
    symbol.textContent = element.symbol;
    const name = document.createElement("span");
    name.className = "element-name";
    name.textContent = element.name;
    button.append(number, symbol, name);
    grid.append(button);
  });
  [["57–71", 6], ["89–103", 7]].forEach(([label, row]) => {
    const marker = document.createElement("span");
    marker.className = "f-block-marker";
    marker.textContent = label;
    marker.style.gridColumn = 3;
    marker.style.gridRow = row;
    grid.append(marker);
  });
  [["镧系", 9], ["锕系", 10]].forEach(([label, row]) => {
    const marker = document.createElement("span");
    marker.className = "f-block-label";
    marker.textContent = label;
    marker.style.gridColumn = "1 / 3";
    marker.style.gridRow = row;
    grid.append(marker);
  });
}

async function loadPeriodicTable() {
  if (chemistryState.elements.length || chemistryState.elementsLoading) return;
  chemistryState.elementsLoading = true;
  const grid = document.getElementById("periodicTableGrid");
  grid.classList.add("periodic-table-status");
  grid.textContent = "正在加载 118 种元素…";
  try {
    const response = await fetch("/api/elements");
    if (!response.ok) throw await backendError(response);
    const body = await response.json();
    chemistryState.elements = body.elements;
    renderPeriodicTable();
  } catch (error) {
    grid.textContent = `元素周期表加载失败：${error.message}`;
  } finally {
    chemistryState.elementsLoading = false;
  }
}

function openFormulaBuilder() {
  chemistryState.previousFocus = document.activeElement;
  const modal = document.getElementById("chemistryModal");
  document.getElementById("formulaBuilderInput").value = elements.chemicalFormula.value;
  document.getElementById("formulaElementCount").value = "1";
  document.getElementById("selectedElementFeedback").textContent = "设置个数后点击元素，将按顺序追加到化学式末尾。";
  modal.hidden = false;
  scheduleBuilderMolarMass({ immediate: true });
  loadPeriodicTable();
  document.getElementById("formulaBuilderInput").focus();
}

function closeFormulaBuilder() {
  window.clearTimeout(chemistryState.builderTimer);
  chemistryState.builderRequest += 1;
  document.getElementById("chemistryModal").hidden = true;
  chemistryState.previousFocus?.focus();
}

async function applyFormulaBuilder() {
  const button = document.getElementById("applyFormulaButton");
  if (button.disabled) return;
  button.disabled = true;
  window.clearTimeout(chemistryState.builderTimer);
  const request = ++chemistryState.builderRequest;
  try {
    const result = await resolveMolarMass(document.getElementById("formulaBuilderInput").value.trim());
    if (request !== chemistryState.builderRequest || document.getElementById("chemistryModal").hidden) return;
    elements.chemicalFormula.value = result.formula;
    elements.chemicalFormula.classList.remove("invalid");
    closeFormulaBuilder();
    setMainMolarMass(result);
    renderRepetitionTable();
    markDirty();
    showToast(`已应用 ${result.formula}，M = ${formatNumber(result.molarMass)} g/mol。`);
  } catch (error) {
    if (request !== chemistryState.builderRequest || document.getElementById("chemistryModal").hidden) return;
    setBuilderCalculation(null, error.message);
    document.getElementById("formulaBuilderInput").focus();
  } finally {
    button.disabled = false;
  }
}

function initializeChemistry() {
  const presetContainer = document.getElementById("formulaPresets");
  FORMULA_PRESETS.forEach(([formula, label]) => {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "formula-preset";
    button.dataset.formulaPreset = formula;
    const name = document.createElement("span");
    name.textContent = label;
    const formulaText = document.createElement("code");
    formulaText.append(formattedFormula(formula));
    button.append(name, formulaText);
    presetContainer.append(button);
  });
  const hydrateContainer = document.getElementById("hydrateShortcuts");
  HYDRATE_SHORTCUTS.forEach((formula) => {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "button button-quiet";
    button.dataset.formulaAppend = formula;
    button.append(formattedFormula(formula));
    hydrateContainer.append(button);
  });

  elements.chemicalFormula.addEventListener("input", () => {
    elements.chemicalFormula.classList.remove("invalid");
    elements.chemicalFormula.removeAttribute("aria-invalid");
    scheduleMainMolarMass();
    renderRepetitionTable();
    markDirty();
  });
  document.getElementById("openFormulaBuilder").addEventListener("click", openFormulaBuilder);
  document.getElementById("closeFormulaBuilder").addEventListener("click", closeFormulaBuilder);
  document.getElementById("cancelFormulaButton").addEventListener("click", closeFormulaBuilder);
  document.getElementById("applyFormulaButton").addEventListener("click", applyFormulaBuilder);
  document.getElementById("chemistryModal").addEventListener("click", (event) => {
    if (event.target.id === "chemistryModal") closeFormulaBuilder();
  });
  document.getElementById("formulaBuilderInput").addEventListener("input", () => scheduleBuilderMolarMass());
  document.getElementById("clearFormulaButton").addEventListener("click", () => {
    document.getElementById("formulaBuilderInput").value = "";
    scheduleBuilderMolarMass({ immediate: true });
    document.getElementById("formulaBuilderInput").focus();
  });
  document.getElementById("periodicTableGrid").addEventListener("click", (event) => {
    const button = event.target.closest("[data-element-symbol]");
    if (!button) return;
    const countInput = document.getElementById("formulaElementCount");
    const count = Number(countInput.value);
    if (!Number.isInteger(count) || count < 1 || count > 9999) {
      document.getElementById("selectedElementFeedback").textContent = "元素个数必须是 1–9999 的整数。";
      countInput.focus();
      return;
    }
    const fragment = `${button.dataset.elementSymbol}${count === 1 ? "" : count}`;
    const input = document.getElementById("formulaBuilderInput");
    input.value += fragment;
    document.getElementById("selectedElementFeedback").textContent = `已添加 ${button.dataset.elementSymbol} × ${count}；可继续点击元素，或直接编辑化学式。`;
    scheduleBuilderMolarMass();
  });
  document.getElementById("formulaPresetArea").addEventListener("click", (event) => {
    const preset = event.target.closest("[data-formula-preset]");
    const append = event.target.closest("[data-formula-append]");
    if (!preset && !append) return;
    const input = document.getElementById("formulaBuilderInput");
    input.value = preset ? preset.dataset.formulaPreset : input.value + append.dataset.formulaAppend;
    scheduleBuilderMolarMass();
  });
}
