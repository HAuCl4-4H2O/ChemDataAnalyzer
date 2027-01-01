const REPETITION_METHOD_LABELS = {
  values: "仅统计测量值",
  direct: "直接滴定",
  back: "返滴定",
  solid: "固体质量分数",
  standardize: "固体基准物标定",
};
const SOLID_METHODS = ["solid", "standardize"];
const REPETITION_FIELD_IDS = {
  analyte_volume: "analyteVolume",
  titrant_concentration: "titrantConcentration",
  analyte_coefficient: "analyteCoefficient",
  titrant_coefficient: "titrantCoefficient",
  excess_concentration: "excessConcentration",
  excess_volume: "excessVolume",
  excess_primary_coefficient: "excessPrimaryCoefficient",
  excess_back_coefficient: "excessBackCoefficient",
};
const REPETITION_REQUIRED_FIELDS = {
  direct: ["analyte_volume", "titrant_concentration", "analyte_coefficient", "titrant_coefficient"],
  back: [
    "analyte_volume", "titrant_concentration", "excess_concentration", "excess_volume",
    "analyte_coefficient", "excess_primary_coefficient", "excess_back_coefficient", "titrant_coefficient",
  ],
  solid: ["titrant_concentration", "analyte_coefficient", "titrant_coefficient"],
  standardize: ["analyte_coefficient", "titrant_coefficient"],
};
const REPETITION_EXPLANATIONS = {
  values: {
    reaction: "",
    analyteCoefficient: "",
    titrantCoefficient: "",
    legend: "xᵢ 第 i 次测量值 · n 测量次数 · s 样本标准差 · u(mean) 平均值标准不确定度。",
  },
  direct: {
    reaction: "a A + b T → 产物",
    analyteCoefficient: "a：反应式中待测物 A 的系数。",
    titrantCoefficient: "b：反应式中滴定液 T 的系数。",
    legend: "A 待测物 · T 滴定液 · c 浓度（mol/L）· V 体积（mL）；a、b 是反应式系数，按最简整数比填写。",
  },
  back: {
    reaction: "主反应 a A + b₁ B；返滴反应 b₂ B + t T",
    analyteCoefficient: "a：主反应中待测物 A 的系数。",
    titrantCoefficient: "t：返滴反应中返滴定剂 T 的系数。",
    legend: "A 待测物 · B 先加入的过量试剂 · T 返滴定剂 · c 浓度（mol/L）· V 体积（mL）；a、b₁、b₂、t 是各反应式中的系数。",
  },
  solid: {
    reaction: "a A + b T → 产物",
    analyteCoefficient: "a：反应式中固体待测物 A 的系数。",
    titrantCoefficient: "b：反应式中滴定液 T 的系数。",
    legend: "A 固体待测物 · T 滴定液 · c(T) 滴定液浓度（mol/L）· V(T) 滴定体积（mL）· M(A) 摩尔质量（g/mol）· m(sample) 该行称样质量（g）。",
  },
  standardize: {
    reaction: "a S + b T → 产物",
    analyteCoefficient: "a：反应式中基准物 S 的系数。",
    titrantCoefficient: "b：反应式中滴定液 T 的系数。",
    legend: "S 固体基准物 · T 待标定的滴定液 · m(S) 该行基准物质量（g）· M(S) 摩尔质量（g/mol）· V(T) 滴定体积（mL）。",
  },
};
const SOLID_SPECIES = {
  solid: {
    formulaHint: "待测固体 A 的化学式，只用于由 Python 计算摩尔质量 M(A)，不推断反应式或系数。",
    molarMassLabel: "摩尔质量 M(A)",
    massHeader: "称样质量 m(A) / g ",
  },
  standardize: {
    formulaHint: "基准物 S 的化学式，只用于由 Python 计算摩尔质量 M(S)，不推断反应式或系数。",
    molarMassLabel: "摩尔质量 M(S)",
    massHeader: "基准物质量 m(S) / g ",
  },
};

function exampleRepeatRows() {
  return [
    ["sample_A", "12.00"],
    ["sample_A", "11.98"],
    ["sample_A", "12.02"],
  ].map(([sampleId, value]) => ({ id: nextRowId++, sampleId, value, mass: "" }));
}

function repetitionPayload() {
  const method = elements.repeatMethod.value;
  const solid = SOLID_METHODS.includes(method);
  const titration = { chemical_formula: solid ? elements.chemicalFormula.value.trim() : "" };
  Object.entries(REPETITION_FIELD_IDS).forEach(([field, id]) => {
    titration[field] = document.getElementById(id).value;
  });
  return {
    mode: "repeat",
    method,
    unit: elements.repeatUnit.value.trim(),
    measurements: state.repeatRows.map((row) => ({
      sampleId: row.sampleId,
      value: row.value,
      ...(solid ? { mass: row.mass } : {}),
    })),
    titration,
  };
}

function repeatDataSignature() {
  const payload = repetitionPayload();
  if (payload.method !== "values") {
    const required = REPETITION_REQUIRED_FIELDS[payload.method];
    payload.titration = Object.fromEntries([
      ...(SOLID_METHODS.includes(payload.method) ? ["chemical_formula"] : []),
      ...required,
    ].map((field) => [field, payload.titration[field]]));
  } else {
    payload.titration = {};
  }
  return JSON.stringify(payload);
}

function validateRepetition() {
  const errors = [];
  const method = elements.repeatMethod.value;
  const solid = SOLID_METHODS.includes(method);
  if (!state.repeatRows.length) {
    errors.push({ global: true, message: "至少需要一条重复测量记录。" });
    return errors;
  }
  state.repeatRows.forEach((row, index) => {
    const line = index + 1;
    if (!row.sampleId.trim()) {
      errors.push({ rowId: row.id, field: "sampleId", message: `第 ${line} 行：样品编号不能为空。` });
    }
    const value = finiteNumber(row.value);
    if (!String(row.value).trim()) {
      errors.push({ rowId: row.id, field: "value", message: `第 ${line} 行：测量值不能为空。` });
    } else if (value === null) {
      errors.push({ rowId: row.id, field: "value", message: `第 ${line} 行：测量值必须是有限数值。` });
    } else if (method !== "values" && value <= 0) {
      errors.push({ rowId: row.id, field: "value", message: `第 ${line} 行：滴定体积必须大于零。` });
    }
    if (solid) {
      const mass = finiteNumber(row.mass);
      if (!String(row.mass ?? "").trim()) {
        errors.push({ rowId: row.id, field: "mass", message: `第 ${line} 行：称样质量不能为空。` });
      } else if (mass === null || mass <= 0) {
        errors.push({ rowId: row.id, field: "mass", message: `第 ${line} 行：称样质量必须是有限正数，单位为 g。` });
      }
    }
  });
  if (solid && !elements.chemicalFormula.value.trim()) {
    errors.push({ global: true, settingId: "chemicalFormula", message: "请填写固体化学式，或通过元素周期表搭建。" });
  }
  if (method !== "values") {
    REPETITION_REQUIRED_FIELDS[method].forEach((field) => {
      const id = REPETITION_FIELD_IDS[field];
      const value = finiteNumber(document.getElementById(id).value);
      if (value === null || value <= 0) {
        errors.push({ global: true, settingId: id, message: `${document.getElementById(id).closest("label").textContent.trim()} 必须是有限正数。` });
      }
    });
  }
  return errors;
}

function renderRepetitionSettings() {
  const method = elements.repeatMethod.value;
  const solid = SOLID_METHODS.includes(method);
  document.querySelectorAll(".repeat-values-only").forEach((node) => { node.hidden = method !== "values"; });
  document.querySelectorAll(".repeat-titration-only").forEach((node) => { node.hidden = method === "values"; });
  elements.backTitrationFields.hidden = method !== "back";
  elements.solidFormulaFields.hidden = !solid;
  elements.analyteVolumeField.hidden = solid;
  elements.titrantConcentrationField.hidden = method === "standardize";
  document.getElementById("loadRepeatExampleButton").hidden = solid;
  document.getElementById("loadSolidExampleButton").hidden = !solid;
  elements.repeatValueHeader.textContent = method === "values" ? "测量值" : "滴定液体积 / mL";
  elements.repeatMassHeader.hidden = !solid;
  elements.analyteCoefficientLabel.firstChild.textContent = method === "standardize" ? "基准物反应系数 a" : solid ? "固体待测物反应系数 a" : "待测物反应系数 a";
  elements.titrantCoefficientLabel.firstChild.textContent = method === "back" ? "返滴定剂反应系数 t" : "滴定液反应系数 b";
  elements.repeatFormula.textContent = {
    values: "mean = Σxᵢ/n；s = √[Σ(xᵢ − mean)²/(n − 1)]；u(mean) = s/√n",
    direct: "c(A) = (a/b) · c(T) · V(T) / V(A)",
    back: "c(A) = (a/b₁) · [c(B)V(B) − (b₂/t)c(T)V(T)] / V(A)",
    solid: "w(A)/% = (a/b) · c(T) · V(T) · M(A) · 100 / [1000 · m(sample)]",
    standardize: "c(T) = (b/a) · m(S) · 1000 / [M(S) · V(T)]",
  }[method];
  const explanation = REPETITION_EXPLANATIONS[method];
  elements.analyteCoefficientHint.textContent = explanation.analyteCoefficient;
  elements.titrantCoefficientHint.textContent = explanation.titrantCoefficient;
  elements.repeatReaction.textContent = explanation.reaction;
  elements.repeatReactionLabel.hidden = method === "values";
  elements.repeatReaction.hidden = method === "values";
  elements.repeatSymbolLegend.textContent = explanation.legend;
  if (solid) {
    elements.chemicalFormulaHint.textContent = SOLID_SPECIES[method].formulaHint;
    elements.molarMassLabel.textContent = SOLID_SPECIES[method].molarMassLabel;
    elements.repeatMassHeader.firstChild.textContent = SOLID_SPECIES[method].massHeader;
  }
  elements.repeatUncertaintyScope.textContent = method === "values"
    ? "测量值按原单位统计，可填写单位。± 仅表示平行测量的平均值标准不确定度，不是 95% 置信区间。"
    : solid
      ? "质量以 g、体积以 mL、摩尔质量以 g/mol 输入或计算。± 仅来自滴定体积重复性；称样质量、摩尔质量和化学计量参数暂按精确值处理。"
      : "体积均以 mL 输入，浓度以 mol/L 输出。± 仅包含平行测量的重复性；尚未计入滴定液标定、移液和定容等不确定度。";
  document.getElementById("repeatUncertaintyTitle").textContent = solid ? "固体参数的不确定度范围" : "滴定不确定度范围";
  document.getElementById("repeatUncertaintyNote").textContent = solid
    ? "当前 u 为换算结果的 s/√n，不包含天平称量、原子量、滴定液浓度（质量分数法）或其他系统来源；摩尔质量只用于化学计量换算。"
    : "化学计量系数、滴定液浓度、取样体积和过量试剂参数暂按精确值处理；需要完整测量不确定度时还应另行纳入其来源。";
  scheduleMainMolarMass({ immediate: true });
  renderRepetitionTable();
}

function renderRepetitionMetadata() {
  const samples = new Set(state.repeatRows.map((row) => row.sampleId.trim()).filter(Boolean));
  elements.repeatRecordCount.textContent = `${state.repeatRows.length} 条记录`;
  elements.repeatSampleCount.textContent = `${samples.size} 个样品`;
  elements.footerMetadata.textContent = `${state.repeatRows.length} 条记录 · ${state.mode === "local" ? "本地 Python 重复测量" : "网页版界面预览"}`;
}

function renderRepetitionTable() {
  elements.repeatTbody.replaceChildren();
  const valid = state.repeatAnalysis && state.repeatAnalyzedSignature === repeatDataSignature();
  state.repeatRows.forEach((row, index) => {
    const rowErrors = state.repeatErrors.filter((error) => error.rowId === row.id);
    const tr = document.createElement("tr");
    tr.dataset.rowId = row.id;
    if (rowErrors.length) tr.classList.add("row-invalid");
    const number = document.createElement("td");
    number.className = "row-number";
    number.textContent = index + 1;
    tr.append(number);
    const fields = ["sampleId", "value", ...(SOLID_METHODS.includes(elements.repeatMethod.value) ? ["mass"] : [])];
    const labels = { sampleId: "样品编号", value: "测量值", mass: "称样质量，单位 g" };
    fields.forEach((field) => {
      const cell = document.createElement("td");
      const input = document.createElement("input");
      input.className = "cell-input";
      input.value = row[field] ?? "";
      input.dataset.repeatField = field;
      input.dataset.rowId = row.id;
      input.inputMode = field === "sampleId" ? "text" : "decimal";
      input.placeholder = { sampleId: "例如 sample_A", value: "有限数值", mass: "如 0.2000" }[field];
      input.setAttribute("aria-label", `${labels[field]}，第 ${index + 1} 行`);
      const error = rowErrors.find((item) => item.field === field);
      if (error) {
        input.classList.add("invalid");
        input.setAttribute("aria-invalid", "true");
        input.title = error.message;
      }
      cell.append(input);
      tr.append(cell);
    });
    const statusCell = document.createElement("td");
    const status = document.createElement("span");
    status.className = `row-status ${rowErrors.length ? "invalid" : valid ? "valid" : ""}`;
    status.textContent = rowErrors.length ? "需修正" : valid ? "有效" : "待分析";
    statusCell.append(status);
    tr.append(statusCell);
    const actionCell = document.createElement("td");
    const button = document.createElement("button");
    button.type = "button";
    button.className = "delete-row";
    button.dataset.deleteRepeatRow = row.id;
    button.setAttribute("aria-label", `删除第 ${index + 1} 行`);
    button.innerHTML = '<svg><use href="#icon-trash"></use></svg>';
    actionCell.append(button);
    tr.append(actionCell);
    elements.repeatTbody.append(tr);
  });
  elements.repeatDataEmptyState.hidden = state.repeatRows.length > 0;
  renderRepetitionMetadata();
}

function clearRepetitionErrors() {
  state.repeatErrors = [];
  elements.repeatErrorSummary.hidden = true;
  elements.repeatErrorSummaryList.replaceChildren();
}

function showRepetitionErrors(errors) {
  state.repeatErrors = errors;
  renderRepetitionTable();
  elements.repeatErrorSummary.hidden = false;
  const serverError = errors.some((error) => error.server);
  elements.repeatErrorSummaryTitle.textContent = serverError ? "分析请求失败" : `发现 ${errors.length} 个输入问题`;
  elements.repeatErrorSummaryList.replaceChildren();
  errors.slice(0, 6).forEach((error) => {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "error-link";
    button.textContent = error.message;
    if (error.rowId) {
      button.dataset.repeatErrorRow = error.rowId;
      button.dataset.repeatErrorField = error.field;
    } else if (error.settingId) {
      button.dataset.repeatErrorSetting = error.settingId;
    }
    elements.repeatErrorSummaryList.append(button);
  });
}

function refreshRepetitionState() {
  const stale = Boolean(state.repeatAnalysis && state.repeatAnalyzedSignature !== repeatDataSignature());
  elements.exportButton.disabled = !state.repeatAnalysis || stale || state.validating || state.exporting;
  elements.runButton.disabled = state.validating;
  document.querySelectorAll(".run-analysis-shortcut").forEach((button) => { button.disabled = state.validating; });
  elements.runButton.querySelector("span").textContent = state.validating ? "分析中…" : "开始分析";
  if (state.validating) {
    setStatus("busy", "正在校验数据并计算重复测量结果…");
  } else if (stale) {
    setStatus("warning", "数据或滴定参数已修改，请重新分析后再导出。 ");
  } else if (state.repeatAnalysis) {
    setStatus("success", `分析完成：${state.repeatAnalysis.results.length} 个样品，${REPETITION_METHOD_LABELS[state.repeatAnalysis.method]}。`);
  } else {
    setStatus("neutral", "等待有效重复测量数据；可载入滴定示例或直接编辑网格。 ");
  }
}

function appendRepetitionCells(tbody, values, classNames = {}) {
  const row = document.createElement("tr");
  values.forEach((value, index) => {
    const cell = document.createElement("td");
    cell.textContent = value;
    if (classNames[index]) cell.className = classNames[index];
    row.append(cell);
  });
  tbody.append(row);
}

function renderRepetitionAnalysis() {
  const analysis = state.repeatAnalysis;
  elements.repeatSummaryEmpty.hidden = Boolean(analysis);
  elements.repeatSummaryContent.hidden = !analysis;
  elements.repeatResultsEmpty.hidden = Boolean(analysis);
  elements.repeatResultsContent.hidden = !analysis;
  elements.resultCountBadge.hidden = !analysis || analysis.results.length === 0;
  elements.resultCountBadge.textContent = analysis?.results.length ?? 0;
  if (!analysis) {
    elements.repeatSummaryRows.replaceChildren();
    elements.repeatDetailRows.replaceChildren();
    elements.repeatResultRows.replaceChildren();
    return;
  }

  const measurementUnit = analysis.measurementUnit || "无单位";
  const resultUnit = analysis.resultUnit || "无单位";
  elements.repeatSummaryUnit.textContent = `单位：${measurementUnit}`;
  elements.repeatResultUnitLabel.textContent = `结果单位：${resultUnit}`;
  const solid = SOLID_METHODS.includes(analysis.method);
  elements.repeatDetailMassHeader.hidden = !solid;
  elements.repeatDetailMassHeader.textContent = analysis.method === "standardize" ? "基准物质量 / g" : "称样质量 / g";
  elements.repeatDetailValueHeader.textContent = analysis.method === "values" ? `测量值${analysis.measurementUnit ? ` / ${measurementUnit}` : ""}` : "滴定体积 / mL";
  elements.repeatDetailResultHeader.textContent = `${analysis.method === "values" ? "统计输入值" : analysis.method === "solid" ? "单次质量分数" : "单次浓度"}${analysis.resultUnit ? ` / ${resultUnit}` : ""}`;
  if (solid) {
    elements.molarMassValue.textContent = `${formatNumber(analysis.parameters.molar_mass)} g/mol`;
  }
  elements.repeatSummaryRows.replaceChildren();
  analysis.summaries.forEach((item) => {
    appendRepetitionCells(elements.repeatSummaryRows, [
      item.sampleId, item.n, formatNumber(item.mean), formatNumber(item.sampleVariance),
      formatNumber(item.stddev), formatNumber(item.meanUncertainty),
      item.rsd === null ? "—" : `${formatNumber(item.rsd)}%`,
    ], { 0: "sample-id-cell" });
  });

  elements.repeatDetailRows.replaceChildren();
  analysis.measurements.forEach((item, index) => {
    appendRepetitionCells(elements.repeatDetailRows, [
      index + 1,
      item.sampleId,
      formatNumber(item.value),
      ...(solid ? [formatNumber(item.mass)] : []),
      formatNumber(item.resultValue),
    ], { 1: "sample-id-cell" });
  });

  elements.repeatResultRows.replaceChildren();
  analysis.results.forEach((item) => {
    const warning = item.n < 2 ? "n = 1，u 无定义" : item.rsd === null ? "零均值，RSD 无定义" : "有效";
    const result = `${formatWithUncertainty(item.mean, item.meanUncertainty)}${analysis.resultUnit ? ` ${analysis.resultUnit}` : ""}`;
    appendRepetitionCells(elements.repeatResultRows, [
      item.sampleId, item.n, result, formatNumber(item.stddev),
      item.rsd === null ? "—" : `${formatNumber(item.rsd)}%`, warning,
    ], { 0: "sample-id-cell", 2: "reported-result" });
  });
  elements.repeatResultSummary.textContent = `${analysis.results.length} 个样品 · ${REPETITION_METHOD_LABELS[analysis.method]}`;
}

async function runRepetitionAnalysis({ navigate = true } = {}) {
  if (state.validating) return;
  state.validating = true;
  clearErrors();
  refreshState();
  const requestedSignature = repeatDataSignature();
  const errors = validateRepetition();
  let analysis = null;
  if (!errors.length) {
    try {
      analysis = await requestAnalysis(repetitionPayload());
    } catch (error) {
      errors.push({ global: true, server: true, message: error.message });
    }
  }
  state.validating = false;
  if (errors.length) {
    switchView("data");
    showRepetitionErrors(errors);
    refreshState();
    setStatus("error", errors.some((error) => error.server) ? `分析请求失败：${errors[0].message}` : `分析未完成：发现 ${errors.length} 个输入问题。`);
    elements.repeatErrorSummary.scrollIntoView({ behavior: "smooth", block: "nearest" });
    return;
  }
  state.repeatAnalysis = analysis;
  state.repeatAnalyzedSignature = requestedSignature;
  clearErrors();
  renderRepetitionTable();
  renderRepetitionAnalysis();
  refreshState();
  showToast("Python 分析完成，重复测量统计和最终结果已更新。");
  if (navigate) switchView("calibration");
}

function loadRepetitionExample() {
  if (state.repeatRows.length && !window.confirm("载入示例将替换当前重复测量记录，是否继续？")) return;
  state.repeatRows = exampleRepeatRows();
  state.repeatAnalysis = null;
  state.repeatAnalyzedSignature = null;
  elements.repeatMethod.value = "direct";
  elements.repeatUnit.value = "mL";
  const defaults = {
    analyteVolume: "25.00", titrantConcentration: "0.1000", analyteCoefficient: "1", titrantCoefficient: "1",
    excessConcentration: "0.1000", excessVolume: "50.00", excessPrimaryCoefficient: "2", excessBackCoefficient: "1",
  };
  Object.entries(defaults).forEach(([id, value]) => { document.getElementById(id).value = value; });
  clearErrors();
  renderRepetitionSettings();
  renderRepetitionAnalysis();
  runRepetitionAnalysis({ navigate: false });
}

function loadSolidRepetitionExample() {
  if (state.repeatRows.length && !window.confirm("载入固体示例将替换当前重复测量记录，是否继续？")) return;
  const standardize = elements.repeatMethod.value === "standardize";
  state.repeatRows = (standardize
    ? [["20.00", "0.1060"], ["19.98", "0.1060"], ["20.02", "0.1060"]]
    : [["12.00", "0.2000"], ["11.98", "0.2000"], ["12.02", "0.2000"]]
  ).map(([value, mass]) => ({ id: nextRowId++, sampleId: "sample_A", value, mass }));
  state.repeatAnalysis = null;
  state.repeatAnalyzedSignature = null;
  elements.chemicalFormula.value = "Na2CO3";
  elements.titrantConcentration.value = "0.1000";
  elements.analyteCoefficient.value = "1";
  elements.titrantCoefficient.value = "2";
  clearErrors();
  renderRepetitionSettings();
  renderRepetitionAnalysis();
  runRepetitionAnalysis({ navigate: false });
}

function switchAnalysisKind(kind) {
  if (state.validating || !['calibration', 'repeat'].includes(kind)) return;
  state.analysisKind = kind;
  document.querySelectorAll("[data-analysis-kind]").forEach((button) => {
    const active = button.dataset.analysisKind === kind;
    button.classList.toggle("active", active);
    button.setAttribute("aria-pressed", String(active));
  });
  const repeat = kind === "repeat";
  document.getElementById("importButton").hidden = repeat;
  document.getElementById("secondTabText").textContent = repeat ? "统计汇总" : "校准曲线";
  document.getElementById("resultsTabText").textContent = repeat ? "最终结果" : "结果与不确定度";
  document.getElementById("prototypeDescription").textContent = repeat
    ? "支持纯数值统计、直接/返滴定、固体质量分数和固体基准物标定，并导出可追溯的 XLSX 工作簿。"
    : "数据由本机 Python 后端处理；导出包含完整结果与校准图的 XLSX 工作簿。";
  if (repeat) {
    renderRepetitionSettings();
    renderRepetitionAnalysis();
  } else {
    renderTable();
    renderAnalysis();
  }
  switchView(state.activeView);
  refreshState();
}

function configureExportModal() {
  const repeat = state.analysisKind === "repeat";
  const solid = repeat && SOLID_METHODS.includes(elements.repeatMethod.value);
  const sheets = repeat ? [
    ["Measurements", solid ? "逐次滴定体积、称样质量（g）和换算结果" : "逐次原始测量值、单位和换算结果"],
    ["Summary", "原始记录的均值、方差、标准差、u(平均值) 和 RSD"],
    ["Results", solid ? "各样品质量分数或标定浓度、结果 ± u、单位和统计警告" : "各样品最终结果 ± u、单位和统计警告"],
    ["Settings", solid ? "化学式、Python 计算的摩尔质量、化学计量系数和不确定度范围" : "滴定方法、化学计量系数、浓度、体积和不确定度范围"],
  ] : [
    ["Summary", "重复测量统计与平均值标准不确定度"],
    ["Calibration", "拟合参数、协方差、R² 与校准范围"],
    ["Results", "未知样品浓度、结果 ± u 与外推警告"],
    ["Uncertainty", "灵敏系数、方差贡献及贡献比例"],
    ["Plot", "嵌入的校准曲线 PNG 图像"],
  ];
  document.getElementById("exportTitle").textContent = repeat ? "重复测量工作簿" : "完整分析工作簿";
  document.getElementById("exportDescription").textContent = `分析结果将整理为一个 XLSX 文件，包含以下${repeat ? "四" : "五"}张工作表。`;
  document.getElementById("exportFileName").textContent = repeat ? "repetition_analysis.xlsx" : "analysis.xlsx";
  document.getElementById("exportSheetCount").textContent = `${sheets.length} 个工作表`;
  document.getElementById("exportWorkbookNote").textContent = repeat
    ? solid
      ? "称样质量保留为数值类型；Settings 记录规范化化学式和摩尔质量（g/mol），不确定度仅来自体积重复性。"
      : "数值保留为数值类型；n = 1 时不确定度留空，返滴定计算参数完整记录在 Settings。"
    : "工作簿由本地 Python 后端实时生成，数值保留为数值类型，Plot 工作表内嵌校准曲线。";
  const list = document.getElementById("sheetPreviewList");
  list.replaceChildren();
  sheets.forEach(([name, description]) => {
    const item = document.createElement("li");
    const title = document.createElement("span");
    const text = document.createElement("p");
    title.textContent = name;
    text.textContent = description;
    item.append(title, text);
    list.append(item);
  });
}

function initializeRepetition() {
  document.querySelectorAll("[data-analysis-kind]").forEach((button) => {
    button.addEventListener("click", () => switchAnalysisKind(button.dataset.analysisKind));
  });
  elements.repeatMethod.addEventListener("change", () => {
    renderRepetitionSettings();
    markDirty();
  });
  elements.repeatUnit.addEventListener("input", () => {
    renderRepetitionTable();
    markDirty();
  });
  document.querySelectorAll("[data-titration-field]").forEach((input) => {
    input.addEventListener("input", () => {
      input.classList.remove("invalid");
      renderRepetitionTable();
      markDirty();
    });
  });
  elements.repeatTbody.addEventListener("input", (event) => {
    const input = event.target.closest("[data-repeat-field]");
    if (!input) return;
    const row = state.repeatRows.find((item) => item.id === Number(input.dataset.rowId));
    if (!row) return;
    row[input.dataset.repeatField] = input.value;
    input.classList.remove("invalid");
    input.removeAttribute("aria-invalid");
    input.removeAttribute("title");
    const tableRow = input.closest("tr");
    tableRow.classList.remove("row-invalid");
    tableRow.querySelector(".row-status").className = "row-status";
    tableRow.querySelector(".row-status").textContent = "待分析";
    markDirty();
  });
  elements.repeatTbody.addEventListener("click", (event) => {
    const button = event.target.closest("[data-delete-repeat-row]");
    if (!button) return;
    state.repeatRows = state.repeatRows.filter((row) => row.id !== Number(button.dataset.deleteRepeatRow));
    if (!state.repeatRows.length) {
      state.repeatAnalysis = null;
      state.repeatAnalyzedSignature = null;
      renderRepetitionAnalysis();
    }
    renderRepetitionTable();
    markDirty();
  });
  elements.repeatErrorSummaryList.addEventListener("click", (event) => {
    const rowButton = event.target.closest("[data-repeat-error-row]");
    if (rowButton) {
      const input = elements.repeatTbody.querySelector(`[data-row-id="${rowButton.dataset.repeatErrorRow}"][data-repeat-field="${rowButton.dataset.repeatErrorField}"]`);
      input?.focus();
      return;
    }
    const settingButton = event.target.closest("[data-repeat-error-setting]");
    if (settingButton) document.getElementById(settingButton.dataset.repeatErrorSetting)?.focus();
  });
  document.getElementById("addRepeatRowButton").addEventListener("click", () => {
    const row = { id: nextRowId++, sampleId: "", value: "", mass: "" };
    state.repeatRows.push(row);
    renderRepetitionTable();
    markDirty();
    elements.repeatTbody.querySelector(`[data-row-id="${row.id}"][data-repeat-field="sampleId"]`)?.focus();
  });
  document.getElementById("loadRepeatExampleButton").addEventListener("click", loadRepetitionExample);
  document.getElementById("loadSolidExampleButton").addEventListener("click", loadSolidRepetitionExample);
  document.querySelector('[data-action="load-repeat-example"]').addEventListener("click", loadRepetitionExample);
  document.getElementById("clearRepeatDataButton").addEventListener("click", () => {
    if (state.repeatRows.length && !window.confirm("确定清空当前重复测量记录吗？")) return;
    state.repeatRows = [];
    state.repeatAnalysis = null;
    state.repeatAnalyzedSignature = null;
    clearRepetitionErrors();
    renderRepetitionTable();
    renderRepetitionAnalysis();
    refreshState();
  });
  renderRepetitionSettings();
  renderRepetitionAnalysis();
}
