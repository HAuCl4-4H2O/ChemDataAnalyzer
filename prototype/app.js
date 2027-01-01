const SVG_NS = "http://www.w3.org/2000/svg";
const FIELD_LABELS = {
  sampleId: "样品编号",
  sampleType: "类型",
  concentration: "浓度",
  response: "响应",
};
const COMPONENT_LABELS = {
  unknown_mean_response: "未知平均响应",
  calibration_slope: "校准斜率",
  calibration_intercept: "校准截距",
  slope_intercept_covariance: "斜率—截距协方差",
};

let nextRowId = 1;
const exampleRows = () => [
  ["std_0", "standard", "0", "0.5"],
  ["std_1", "standard", "1", "2.5"],
  ["std_2", "standard", "2", "4.5"],
  ["sample_A", "unknown", "", "2.4"],
  ["sample_A", "unknown", "", "2.6"],
].map(([sampleId, sampleType, concentration, response]) => ({
  id: nextRowId++, sampleId, sampleType, concentration, response,
}));

const state = {
  rows: exampleRows(),
  analysis: null,
  analyzedSignature: null,
  selectedResultId: null,
  analysisKind: "calibration",
  repeatRows: exampleRepeatRows(),
  repeatAnalysis: null,
  repeatAnalyzedSignature: null,
  repeatErrors: [],
  activeView: "data",
  mode: "local",
  validating: false,
  exporting: false,
  errors: [],
  previousFocus: null,
};

const elements = {
  tbody: document.getElementById("measurementRows"),
  csvInput: document.getElementById("csvInput"),
  runButton: document.getElementById("runButton"),
  exportButton: document.getElementById("exportButton"),
  errorSummary: document.getElementById("errorSummary"),
  errorSummaryTitle: document.getElementById("errorSummaryTitle"),
  errorSummaryList: document.getElementById("errorSummaryList"),
  dataEmptyState: document.getElementById("dataEmptyState"),
  recordCount: document.getElementById("recordCount"),
  sampleCount: document.getElementById("sampleCount"),
  concentrationUnit: document.getElementById("concentrationUnit"),
  responseUnit: document.getElementById("responseUnit"),
  plotTitleInput: document.getElementById("plotTitleInput"),
  plotTitlePosition: document.getElementById("plotTitlePosition"),
  xAxisLabel: document.getElementById("xAxisLabel"),
  yAxisLabel: document.getElementById("yAxisLabel"),
  showUnknownPoints: document.getElementById("showUnknownPoints"),
  unknownLegend: document.getElementById("unknownLegend"),
  analysisStateLabel: document.getElementById("analysisStateLabel"),
  statusDot: document.getElementById("statusDot"),
  statusMessage: document.getElementById("statusMessage"),
  footerMetadata: document.getElementById("footerMetadata"),
  resultCountBadge: document.getElementById("resultCountBadge"),
  calibrationEmpty: document.getElementById("calibrationEmpty"),
  calibrationContent: document.getElementById("calibrationContent"),
  resultsEmpty: document.getElementById("resultsEmpty"),
  resultsContent: document.getElementById("resultsContent"),
  resultsEmptyTitle: document.getElementById("resultsEmptyTitle"),
  resultsEmptyDescription: document.getElementById("resultsEmptyDescription"),
  resultRows: document.getElementById("resultRows"),
  resultSummary: document.getElementById("resultSummary"),
  sampleSelect: document.getElementById("sampleSelect"),
  selectedSampleTitle: document.getElementById("selectedSampleTitle"),
  contributionChart: document.getElementById("contributionChart"),
  combinedUncertainty: document.getElementById("combinedUncertainty"),
  budgetRows: document.getElementById("budgetRows"),
  resultWarning: document.getElementById("resultWarning"),
  repeatTbody: document.getElementById("repeatMeasurementRows"),
  repeatMethod: document.getElementById("repeatMethod"),
  repeatUnit: document.getElementById("repeatUnit"),
  repeatValueHeader: document.getElementById("repeatValueHeader"),
  repeatRecordCount: document.getElementById("repeatRecordCount"),
  repeatSampleCount: document.getElementById("repeatSampleCount"),
  repeatDataEmptyState: document.getElementById("repeatDataEmptyState"),
  repeatErrorSummary: document.getElementById("repeatErrorSummary"),
  repeatErrorSummaryTitle: document.getElementById("repeatErrorSummaryTitle"),
  repeatErrorSummaryList: document.getElementById("repeatErrorSummaryList"),
  backTitrationFields: document.getElementById("backTitrationFields"),
  solidFormulaFields: document.getElementById("solidFormulaFields"),
  analyteVolumeField: document.getElementById("analyteVolumeField"),
  titrantConcentrationField: document.getElementById("titrantConcentrationField"),
  analyteCoefficientLabel: document.getElementById("analyteCoefficientLabel"),
  chemicalFormula: document.getElementById("chemicalFormula"),
  molarMassValue: document.getElementById("molarMassValue"),
  molarMassLabel: document.getElementById("molarMassLabel"),
  chemicalFormulaHint: document.getElementById("chemicalFormulaHint"),
  formulaCalculationStatus: document.getElementById("formulaCalculationStatus"),
  repeatMassHeader: document.getElementById("repeatMassHeader"),
  repeatDetailMassHeader: document.getElementById("repeatDetailMassHeader"),
  titrantCoefficientLabel: document.getElementById("titrantCoefficientLabel"),
  analyteCoefficientHint: document.getElementById("analyteCoefficientHint"),
  titrantCoefficientHint: document.getElementById("titrantCoefficientHint"),
  repeatReactionLabel: document.getElementById("repeatReactionLabel"),
  repeatReaction: document.getElementById("repeatReaction"),
  repeatFormula: document.getElementById("repeatFormula"),
  repeatSymbolLegend: document.getElementById("repeatSymbolLegend"),
  repeatUncertaintyScope: document.getElementById("repeatUncertaintyScope"),
  repeatSummaryEmpty: document.getElementById("repeatSummaryEmpty"),
  repeatSummaryContent: document.getElementById("repeatSummaryContent"),
  repeatSummaryRows: document.getElementById("repeatSummaryRows"),
  repeatSummaryUnit: document.getElementById("repeatSummaryUnit"),
  repeatDetailRows: document.getElementById("repeatDetailRows"),
  repeatDetailValueHeader: document.getElementById("repeatDetailValueHeader"),
  repeatDetailResultHeader: document.getElementById("repeatDetailResultHeader"),
  repeatResultUnitLabel: document.getElementById("repeatResultUnitLabel"),
  repeatResultsEmpty: document.getElementById("repeatResultsEmpty"),
  repeatResultsContent: document.getElementById("repeatResultsContent"),
  repeatResultRows: document.getElementById("repeatResultRows"),
  repeatResultSummary: document.getElementById("repeatResultSummary"),
  exportModal: document.getElementById("exportModal"),
  toastRegion: document.getElementById("toastRegion"),
};

function dataSignature() {
  return JSON.stringify(state.rows.map(({ sampleId, sampleType, concentration, response }) => [
    sampleId, sampleType, concentration, response,
  ]));
}

function formatNumber(value) {
  if (value === null || value === undefined || !Number.isFinite(value)) return "—";
  const normalized = Math.abs(value) < 1e-14 ? 0 : value;
  const magnitude = Math.abs(normalized);
  if (magnitude >= 1e6 || (magnitude > 0 && magnitude < 1e-4)) {
    return normalized.toExponential(4).replace("e+", "e");
  }
  return String(Number(normalized.toPrecision(6)));
}

function formatWithUncertainty(value, uncertainty) {
  if (uncertainty === null || uncertainty === undefined) return formatNumber(value);
  return `${formatNumber(value)} ± ${formatNumber(uncertainty)}`;
}

function finiteNumber(raw) {
  const text = String(raw ?? "").trim();
  if (!text) return null;
  const value = Number(text);
  return Number.isFinite(value) ? value : null;
}

function validateMeasurements() {
  const errors = [];
  const groups = new Map();
  if (!state.rows.length) {
    errors.push({ global: true, message: "至少需要一条测量记录。" });
    return errors;
  }

  state.rows.forEach((row, index) => {
    const line = index + 1;
    const sampleId = row.sampleId.trim();
    if (!sampleId) {
      errors.push({ rowId: row.id, field: "sampleId", message: `第 ${line} 行：样品编号不能为空。` });
    }
    if (!['standard', 'unknown'].includes(row.sampleType)) {
      errors.push({ rowId: row.id, field: "sampleType", message: `第 ${line} 行：类型必须为 standard 或 unknown。` });
    }

    const concentrationText = row.concentration.trim();
    if (row.sampleType === "standard") {
      if (!concentrationText) {
        errors.push({ rowId: row.id, field: "concentration", message: `第 ${line} 行：标准样品的浓度不能为空。` });
      } else if (finiteNumber(concentrationText) === null) {
        errors.push({ rowId: row.id, field: "concentration", message: `第 ${line} 行：浓度必须是有限数值。` });
      }
    } else if (concentrationText) {
      errors.push({ rowId: row.id, field: "concentration", message: `第 ${line} 行：未知样品的浓度必须留空。` });
    }

    if (!row.response.trim()) {
      errors.push({ rowId: row.id, field: "response", message: `第 ${line} 行：响应不能为空。` });
    } else if (finiteNumber(row.response) === null) {
      errors.push({ rowId: row.id, field: "response", message: `第 ${line} 行：响应必须是有限数值。` });
    }

    if (sampleId && !errors.some((error) => error.rowId === row.id)) {
      const concentration = row.sampleType === "standard" ? finiteNumber(row.concentration) : null;
      if (groups.has(sampleId)) {
        const first = groups.get(sampleId);
        if (first.sampleType !== row.sampleType) {
          errors.push({ rowId: row.id, field: "sampleType", message: `第 ${line} 行：同一样品编号不能对应不同类型。` });
        } else if (first.concentration !== concentration) {
          errors.push({ rowId: row.id, field: "concentration", message: `第 ${line} 行：同一标准样品的浓度不一致。` });
        }
      } else {
        groups.set(sampleId, { sampleType: row.sampleType, concentration });
      }
    }
  });

  const standards = state.rows.filter((row) => row.sampleType === "standard");
  if (!standards.length) {
    errors.push({ global: true, message: "完整分析至少需要 standard 测量记录。" });
  } else {
    const concentrations = standards.map((row) => finiteNumber(row.concentration)).filter((value) => value !== null);
    if (new Set(concentrations).size < 2) {
      errors.push({ global: true, message: "至少需要两个不同的标准浓度才能拟合。" });
    }
  }
  return errors;
}

function plotOptions() {
  return {
    title: elements.plotTitleInput.value.trim(),
    titlePosition: elements.plotTitlePosition.value,
    showUnknowns: elements.showUnknownPoints.checked,
    xLabel: elements.xAxisLabel.value.trim(),
    xUnit: elements.concentrationUnit.value.trim(),
    yLabel: elements.yAxisLabel.value.trim(),
    yUnit: elements.responseUnit.value.trim(),
  };
}

function analysisPayload() {
  return {
    mode: "calibration",
    measurements: state.rows.map((row) => ({
      sampleId: row.sampleId,
      sampleType: row.sampleType,
      concentration: row.concentration,
      response: row.response,
    })),
    plot: plotOptions(),
  };
}

async function postToBackend(path, payload) {
  try {
    return await fetch(path, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
  } catch (error) {
    throw new Error("无法连接本地 Python 后端，请使用 PYTHONPATH=src python -m chemdatanalyzer.server 启动。");
  }
}

async function backendError(response) {
  try {
    const body = await response.json();
    if (body.error) return new Error(body.error);
  } catch (error) {
    // Fall through to the HTTP status when the server did not return JSON.
  }
  return new Error(`后端请求失败（HTTP ${response.status}）。`);
}

async function requestAnalysis(payload) {
  const response = await postToBackend("/api/analyze", payload);
  if (!response.ok) throw await backendError(response);
  return response.json();
}

function createCellInput(row, field, label) {
  const input = document.createElement("input");
  input.className = "cell-input";
  input.value = row[field];
  input.dataset.field = field;
  input.dataset.rowId = row.id;
  input.setAttribute("aria-label", `${label}，第 ${state.rows.indexOf(row) + 1} 行`);
  if (field === "concentration") {
    input.placeholder = row.sampleType === "unknown" ? "未知样品留空" : "标准浓度";
    input.inputMode = "decimal";
  } else if (field === "response") {
    input.placeholder = "有限数值";
    input.inputMode = "decimal";
  } else {
    input.placeholder = "例如 sample_A";
  }
  return input;
}

function renderTable() {
  elements.tbody.replaceChildren();
  state.rows.forEach((row, index) => {
    const tr = document.createElement("tr");
    tr.dataset.rowId = row.id;
    const rowErrors = state.errors.filter((error) => error.rowId === row.id);
    if (rowErrors.length) tr.classList.add("row-invalid");

    const numberCell = document.createElement("td");
    numberCell.className = "row-number";
    numberCell.textContent = index + 1;
    tr.append(numberCell);

    const idCell = document.createElement("td");
    idCell.append(createCellInput(row, "sampleId", "样品编号"));
    tr.append(idCell);

    const typeCell = document.createElement("td");
    const select = document.createElement("select");
    select.className = "cell-select";
    select.dataset.field = "sampleType";
    select.dataset.rowId = row.id;
    select.setAttribute("aria-label", `样品类型，第 ${index + 1} 行`);
    [["standard", "标准溶液"], ["unknown", "未知样品"]].forEach(([value, label]) => {
      const option = document.createElement("option");
      option.value = value;
      option.textContent = label;
      option.selected = row.sampleType === value;
      select.append(option);
    });
    typeCell.append(select);
    tr.append(typeCell);

    const concentrationCell = document.createElement("td");
    concentrationCell.append(createCellInput(row, "concentration", "浓度"));
    tr.append(concentrationCell);
    const responseCell = document.createElement("td");
    responseCell.append(createCellInput(row, "response", "响应"));
    tr.append(responseCell);

    const statusCell = document.createElement("td");
    const status = document.createElement("span");
    const hasError = rowErrors.length > 0;
    const valid = state.analysis && state.analyzedSignature === dataSignature();
    status.className = `row-status ${hasError ? "invalid" : valid ? "valid" : ""}`;
    status.textContent = hasError ? "需修正" : valid ? "有效" : "待分析";
    statusCell.append(status);
    tr.append(statusCell);

    const actionCell = document.createElement("td");
    const deleteButton = document.createElement("button");
    deleteButton.type = "button";
    deleteButton.className = "delete-row";
    deleteButton.dataset.action = "delete-row";
    deleteButton.dataset.rowId = row.id;
    deleteButton.setAttribute("aria-label", `删除第 ${index + 1} 行`);
    deleteButton.innerHTML = '<svg><use href="#icon-trash"></use></svg>';
    actionCell.append(deleteButton);
    tr.append(actionCell);

    rowErrors.forEach((error) => {
      if (!error.field) return;
      const input = tr.querySelector(`[data-field="${error.field}"]`);
      if (input) {
        input.classList.add("invalid");
        input.setAttribute("aria-invalid", "true");
        input.title = error.message;
      }
    });
    elements.tbody.append(tr);
  });
  elements.dataEmptyState.hidden = state.rows.length > 0;
  renderMetadata();
}

function renderMetadata() {
  if (state.analysisKind === "repeat") {
    renderRepetitionMetadata();
    return;
  }
  const unique = new Map();
  state.rows.forEach((row) => {
    if (row.sampleId.trim()) unique.set(row.sampleId.trim(), row.sampleType);
  });
  const standards = [...unique.values()].filter((type) => type === "standard").length;
  const unknowns = [...unique.values()].filter((type) => type === "unknown").length;
  elements.recordCount.textContent = `${state.rows.length} 条记录`;
  elements.sampleCount.textContent = `${standards} 个标准 · ${unknowns} 个未知样品`;
  elements.footerMetadata.textContent = `${state.rows.length} 条记录 · ${state.mode === "local" ? "本地 Python 分析会话" : "网页版界面预览"}`;
}

function setStatus(kind, message) {
  elements.statusDot.className = `status-dot ${kind}`;
  elements.statusMessage.textContent = message;
  const labelDot = document.createElement("span");
  labelDot.className = `status-dot ${kind}`;
  const labelText = kind === "success" ? "分析结果已就绪" : kind === "warning" ? "结果需要更新" : kind === "error" ? "输入需要修正" : kind === "busy" ? "正在分析" : "等待分析";
  elements.analysisStateLabel.replaceChildren(labelDot, document.createTextNode(labelText));
}

function refreshState() {
  if (state.analysisKind === "repeat") {
    refreshRepetitionState();
    return;
  }
  const stale = Boolean(state.analysis && state.analyzedSignature !== dataSignature());
  elements.exportButton.disabled = !state.analysis || stale || state.validating || state.exporting;
  elements.runButton.disabled = state.validating;
  document.querySelectorAll(".run-analysis-shortcut").forEach((button) => {
    button.disabled = state.validating;
  });
  elements.runButton.querySelector("span").textContent = state.validating ? "分析中…" : "开始分析";
  if (state.validating) {
    setStatus("busy", "正在校验数据并计算校准结果…");
  } else if (stale) {
    setStatus("warning", "数据已修改，现有结果可能已过期；请重新分析后再导出。 ");
  } else if (state.analysis) {
    setStatus("success", `分析完成：${state.analysis.curve.pointCount} 个标准点，${state.analysis.results.length} 个未知样品。`);
  } else {
    setStatus("neutral", "等待有效测量数据；可以载入示例或导入 CSV。");
  }
}

function markDirty() {
  if (state.analysisKind === "repeat") {
    renderRepetitionMetadata();
    refreshState();
    return;
  }
  renderMetadata();
  refreshState();
}

function workspacePanelName(view) {
  if (state.analysisKind === "repeat") {
    return { data: "repeatData", calibration: "repeatSummary", results: "repeatResults" }[view];
  }
  return view;
}

function switchView(view, focusTab = false) {
  state.activeView = view;
  const panelView = workspacePanelName(view);
  document.querySelectorAll("[data-panel]").forEach((panel) => {
    const active = panel.dataset.panel === panelView;
    panel.hidden = !active;
    panel.classList.toggle("active", active);
  });
  document.querySelectorAll("[data-view]").forEach((tab) => {
    const active = tab.dataset.view === view;
    tab.setAttribute("aria-controls", document.querySelector(`[data-panel="${workspacePanelName(tab.dataset.view)}"]`).id);
    tab.classList.toggle("active", active);
    tab.setAttribute("aria-selected", String(active));
    tab.tabIndex = active ? 0 : -1;
    if (active && focusTab) tab.focus();
  });
}

function clearErrors() {
  state.errors = [];
  elements.errorSummary.hidden = true;
  elements.errorSummaryList.replaceChildren();
  clearRepetitionErrors();
}

function showErrors(errors) {
  state.errors = errors;
  renderTable();
  elements.errorSummary.hidden = false;
  const serverError = errors.some((error) => error.server);
  elements.errorSummaryTitle.textContent = serverError
    ? "分析请求失败"
    : `发现 ${errors.length} 个输入问题`;
  elements.errorSummary.querySelector("p").textContent = serverError
    ? "检查本地服务是否运行，或根据后端提示修正数据。"
    : "修正标记的单元格后重新分析。";
  elements.errorSummaryList.replaceChildren();
  errors.slice(0, 5).forEach((error) => {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "error-link";
    button.textContent = error.message;
    if (!error.global) {
      button.dataset.errorRow = error.rowId;
      button.dataset.errorField = error.field;
    }
    elements.errorSummaryList.append(button);
  });
  if (errors.length > 5) {
    const remainder = document.createElement("span");
    remainder.className = "muted-label";
    remainder.textContent = `另有 ${errors.length - 5} 项，请在表格中查看。`;
    elements.errorSummaryList.append(remainder);
  }
}

function runAnalysis(options = {}) {
  return state.analysisKind === "repeat" ? runRepetitionAnalysis(options) : runCalibrationAnalysis(options);
}

async function runCalibrationAnalysis({ navigate = true } = {}) {
  if (state.validating) return;
  state.validating = true;
  clearErrors();
  refreshState();
  const requestedSignature = dataSignature();
  const errors = validateMeasurements();
  let analysis = null;
  if (!errors.length) {
    try {
      analysis = await requestAnalysis(analysisPayload());
    } catch (error) {
      errors.push({ global: true, server: true, message: error.message });
    }
  }
  state.validating = false;
  if (errors.length) {
    switchView("data");
    showErrors(errors);
    refreshState();
    setStatus(
      "error",
      errors.some((error) => error.server)
        ? `分析请求失败：${errors[0].message}`
        : `分析未完成：发现 ${errors.length} 个输入问题。`,
    );
    elements.errorSummary.scrollIntoView({ behavior: "smooth", block: "nearest" });
    return;
  }
  state.analysis = analysis;
  state.analyzedSignature = requestedSignature;
  state.selectedResultId = analysis.results[0]?.sampleId ?? null;
  clearErrors();
  renderTable();
  renderAnalysis();
  refreshState();
  showToast("Python 分析完成，校准曲线和样品结果已更新。");
  if (navigate) switchView("calibration");
}

function renderAnalysis() {
  renderCalibration();
  renderResults();
  const count = state.analysis?.results.length ?? 0;
  elements.resultCountBadge.hidden = !state.analysis || count === 0;
  elements.resultCountBadge.textContent = count;
}

function svgElement(name, attributes = {}, text = null) {
  const node = document.createElementNS(SVG_NS, name);
  Object.entries(attributes).forEach(([key, value]) => node.setAttribute(key, value));
  if (text !== null) node.textContent = text;
  return node;
}

function renderCalibration() {
  const analysis = state.analysis;
  elements.calibrationEmpty.hidden = Boolean(analysis);
  elements.calibrationContent.hidden = !analysis;
  if (!analysis) return;
  const { curve } = analysis;
  const options = plotOptions();
  const equationSign = curve.intercept >= 0 ? "+" : "−";
  const equation = `y = ${formatNumber(curve.slope)}x ${equationSign} ${formatNumber(Math.abs(curve.intercept))}`;
  document.getElementById("plotTitle").textContent = options.title || "校准曲线";
  document.getElementById("fitEquation").textContent = equation;
  document.getElementById("fitSlope").textContent = formatWithUncertainty(curve.slope, curve.slopeUncertainty);
  document.getElementById("fitIntercept").textContent = formatWithUncertainty(curve.intercept, curve.interceptUncertainty);
  document.getElementById("fitRSquared").textContent = formatNumber(curve.rSquared);
  document.getElementById("fitPointCount").textContent = curve.pointCount;
  document.getElementById("fitResidual").textContent = formatNumber(curve.residualStddev);
  document.getElementById("fitCovariance").textContent = formatNumber(curve.covariance);
  document.getElementById("fitDegrees").textContent = curve.residualDegrees;
  document.getElementById("fitMinimum").textContent = `${formatNumber(curve.minimum)} ${options.xUnit}`.trim();
  document.getElementById("fitMaximum").textContent = `${formatNumber(curve.maximum)} ${options.xUnit}`.trim();
  document.getElementById("calibrationRangeBadge").textContent = `校准范围 ${formatNumber(curve.minimum)}–${formatNumber(curve.maximum)} ${options.xUnit}`.trim();
  elements.unknownLegend.hidden = !options.showUnknowns || !analysis.results.length;
  renderPlot(analysis, equation, options);
}

function axisLabel(label, unit) {
  const name = label || "未命名轴";
  return unit ? `${name} / (${unit})` : name;
}

function renderPlot(analysis, equation, options) {
  const { curve } = analysis;
  const unknowns = options.showUnknowns ? analysis.results : [];
  const plot = document.getElementById("calibrationPlot");
  plot.replaceChildren();
  const width = 760;
  const height = 500;
  const titleAtBottom = Boolean(options.title) && options.titlePosition === "bottom";
  const margin = {
    top: options.title && !titleAtBottom ? 58 : 28,
    right: 28,
    bottom: titleAtBottom ? 96 : 68,
    left: 78,
  };
  const innerWidth = width - margin.left - margin.right;
  const innerHeight = height - margin.top - margin.bottom;
  const xValues = [curve.minimum, curve.maximum, ...unknowns.map((result) => result.concentration)];
  const rawXMinimum = Math.min(...xValues);
  const rawXMaximum = Math.max(...xValues);
  const xRange = rawXMaximum - rawXMinimum || 1;
  const xMinimum = rawXMinimum - xRange * 0.08;
  const xMaximum = rawXMaximum + xRange * 0.08;
  const lineValues = [curve.slope * curve.minimum + curve.intercept, curve.slope * curve.maximum + curve.intercept];
  const yValues = [
    ...curve.standards.map((row) => row.response),
    ...lineValues,
    ...unknowns.map((result) => result.mean),
  ];
  const rawYMinimum = Math.min(...yValues);
  const rawYMaximum = Math.max(...yValues);
  const yRange = rawYMaximum - rawYMinimum || Math.max(Math.abs(rawYMaximum), 1);
  const yMinimum = rawYMinimum - yRange * 0.12;
  const yMaximum = rawYMaximum + yRange * 0.12;
  const x = (value) => margin.left + (value - xMinimum) / (xMaximum - xMinimum) * innerWidth;
  const y = (value) => margin.top + innerHeight - (value - yMinimum) / (yMaximum - yMinimum) * innerHeight;

  if (options.title) {
    plot.append(svgElement("text", {
      x: width / 2,
      y: titleAtBottom ? height - 10 : 28,
      class: "plot-title",
      "text-anchor": "middle",
    }, options.title));
  }

  for (let index = 0; index <= 5; index += 1) {
    const xValue = xMinimum + (xMaximum - xMinimum) * index / 5;
    const xPosition = x(xValue);
    plot.append(svgElement("line", { x1: xPosition, y1: margin.top, x2: xPosition, y2: margin.top + innerHeight, class: "plot-grid" }));
    plot.append(svgElement("text", { x: xPosition, y: margin.top + innerHeight + 24, class: "plot-tick", "text-anchor": "middle" }, formatNumber(xValue)));
    const yValue = yMinimum + (yMaximum - yMinimum) * index / 5;
    const yPosition = y(yValue);
    plot.append(svgElement("line", { x1: margin.left, y1: yPosition, x2: margin.left + innerWidth, y2: yPosition, class: "plot-grid" }));
    plot.append(svgElement("text", { x: margin.left - 12, y: yPosition + 4, class: "plot-tick", "text-anchor": "end" }, formatNumber(yValue)));
  }

  plot.append(svgElement("line", { x1: margin.left, y1: margin.top + innerHeight, x2: margin.left + innerWidth, y2: margin.top + innerHeight, class: "plot-axis" }));
  plot.append(svgElement("line", { x1: margin.left, y1: margin.top, x2: margin.left, y2: margin.top + innerHeight, class: "plot-axis" }));
  plot.append(svgElement("text", {
    x: margin.left + innerWidth / 2,
    y: height - (titleAtBottom ? 45 : 17),
    class: "plot-label",
    "text-anchor": "middle",
  }, axisLabel(options.xLabel || "浓度", options.xUnit)));
  const yLabelY = margin.top + innerHeight / 2;
  plot.append(svgElement("text", {
    x: 18,
    y: yLabelY,
    class: "plot-label",
    "text-anchor": "middle",
    transform: `rotate(-90 18 ${yLabelY})`,
  }, axisLabel(options.yLabel || "响应", options.yUnit)));
  plot.append(svgElement("line", { x1: x(curve.minimum), y1: y(lineValues[0]), x2: x(curve.maximum), y2: y(lineValues[1]), class: "plot-fit-line" }));

  curve.standards.forEach((row) => {
    const point = svgElement("circle", { cx: x(row.concentration), cy: y(row.response), r: 6.5, class: "plot-point" });
    point.append(svgElement("title", {}, `${row.sampleId}: (${formatNumber(row.concentration)}, ${formatNumber(row.response)})`));
    plot.append(point);
  });

  unknowns.forEach((result) => {
    const centerX = x(result.concentration);
    const centerY = y(result.mean);
    const size = 7;
    const point = svgElement("path", {
      d: `M ${centerX} ${centerY - size} L ${centerX + size} ${centerY} L ${centerX} ${centerY + size} L ${centerX - size} ${centerY} Z`,
      class: "plot-unknown-point",
    });
    point.append(svgElement("title", {}, `${result.sampleId}: (${formatNumber(result.concentration)}, ${formatNumber(result.mean)})`));
    plot.append(point);
    plot.append(svgElement("text", {
      x: centerX + 11,
      y: centerY - 10,
      class: "plot-unknown-label",
    }, result.sampleId));
  });

  const boxX = margin.left + 18;
  const boxY = margin.top + 16;
  plot.append(svgElement("rect", { x: boxX, y: boxY, width: 252, height: 65, rx: 7, class: "annotation-box" }));
  plot.append(svgElement("text", { x: boxX + 14, y: boxY + 25, class: "annotation-title" }, equation));
  plot.append(svgElement("text", { x: boxX + 14, y: boxY + 49, class: "annotation-text" }, `R² = ${formatNumber(curve.rSquared)}`));
  plot.setAttribute("aria-label", `${options.title || "校准曲线"}，${equation}，R² ${formatNumber(curve.rSquared)}，${curve.pointCount} 个标准测量点，${unknowns.length} 个待测样品点`);
}

function renderResults() {
  const analysis = state.analysis;
  elements.resultsEmpty.hidden = Boolean(analysis?.results.length);
  elements.resultsContent.hidden = !analysis?.results.length;
  const shortcut = elements.resultsEmpty.querySelector("button");
  if (!analysis) {
    elements.resultsEmptyTitle.textContent = "尚未生成样品结果";
    elements.resultsEmptyDescription.textContent = "运行分析后，这里会显示未知样品浓度及不确定度预算。";
    shortcut.hidden = false;
    return;
  }
  if (!analysis.results.length) {
    elements.resultsEmptyTitle.textContent = "当前数据没有未知样品";
    elements.resultsEmptyDescription.textContent = "校准拟合已完成；添加 unknown 类型的测量记录后可查看反算浓度。";
    shortcut.hidden = true;
    return;
  }
  if (!analysis.results.some((result) => result.sampleId === state.selectedResultId)) {
    state.selectedResultId = analysis.results[0].sampleId;
  }
  elements.resultRows.replaceChildren();
  elements.sampleSelect.replaceChildren();
  const extrapolatedCount = analysis.results.filter((result) => result.extrapolated).length;
  elements.resultSummary.textContent = `${analysis.results.length} 个样品 · ${extrapolatedCount ? `${extrapolatedCount} 个外推` : "均在范围内"}`;

  analysis.results.forEach((result) => {
    const tr = document.createElement("tr");
    tr.dataset.resultId = result.sampleId;
    tr.tabIndex = 0;
    tr.classList.toggle("selected", result.sampleId === state.selectedResultId);
    tr.setAttribute("aria-label", `查看 ${result.sampleId} 的不确定度预算`);
    const values = [
      result.sampleId,
      result.n,
      formatWithUncertainty(result.mean, result.meanUncertainty),
      formatWithUncertainty(result.concentration, result.concentrationUncertainty),
    ];
    values.forEach((value, index) => {
      const td = document.createElement("td");
      td.textContent = value;
      if (index === 0) td.className = "sample-id-cell";
      if (index === 3) td.className = "reported-result";
      tr.append(td);
    });
    const statusCell = document.createElement("td");
    const tag = document.createElement("span");
    tag.className = `state-tag ${result.extrapolated ? "warning" : ""}`;
    tag.textContent = result.extrapolated ? "外推结果" : "校准范围内";
    statusCell.append(tag);
    tr.append(statusCell);
    elements.resultRows.append(tr);

    const option = document.createElement("option");
    option.value = result.sampleId;
    option.textContent = result.sampleId;
    option.selected = result.sampleId === state.selectedResultId;
    elements.sampleSelect.append(option);
  });
  renderSelectedResult();
}

function selectResult(sampleId) {
  state.selectedResultId = sampleId;
  elements.sampleSelect.value = sampleId;
  elements.resultRows.querySelectorAll("tr").forEach((row) => {
    row.classList.toggle("selected", row.dataset.resultId === sampleId);
  });
  renderSelectedResult();
}

function renderSelectedResult() {
  const result = state.analysis?.results.find((item) => item.sampleId === state.selectedResultId);
  if (!result) return;
  elements.selectedSampleTitle.textContent = result.sampleId;
  elements.combinedUncertainty.textContent = formatNumber(result.concentrationUncertainty);
  elements.contributionChart.replaceChildren();
  elements.budgetRows.replaceChildren();
  const warnings = [];
  if (result.extrapolated) warnings.push("该浓度超出校准范围，结果已标记为外推。 ");
  if (result.concentrationUncertainty === null) {
    warnings.push("标准不确定度无定义：未知样品至少需要两次测量，且回归残差自由度必须大于零。 ");
  }
  elements.resultWarning.hidden = !warnings.length;
  elements.resultWarning.textContent = warnings.join("");

  if (!result.budget.length) {
    const message = document.createElement("p");
    message.className = "muted-label";
    message.textContent = "当前样品没有可估计的不确定度预算。";
    elements.contributionChart.append(message);
    const cell = document.createElement("td");
    cell.colSpan = 5;
    cell.textContent = "—";
    const row = document.createElement("tr");
    row.append(cell);
    elements.budgetRows.append(row);
    return;
  }

  const maximum = Math.max(...result.budget.map((item) => Math.abs(item.contribution)), 1e-30);
  result.budget.forEach((item) => {
    const row = document.createElement("div");
    row.className = "contribution-row";
    const name = document.createElement("span");
    name.className = "contribution-name";
    name.textContent = COMPONENT_LABELS[item.component];
    const track = document.createElement("div");
    track.className = "contribution-track";
    const bar = document.createElement("div");
    const width = Math.abs(item.contribution) / maximum * 50;
    bar.className = `contribution-bar ${item.contribution < 0 ? "negative" : ""}`;
    bar.style.width = `${width}%`;
    bar.style.left = item.contribution < 0 ? `${50 - width}%` : "50%";
    track.append(bar);
    const value = document.createElement("span");
    value.className = "contribution-value";
    value.textContent = formatNumber(item.contribution);
    row.setAttribute("aria-label", `${COMPONENT_LABELS[item.component]}：方差贡献 ${formatNumber(item.contribution)}`);
    row.append(name, track, value);
    elements.contributionChart.append(row);

    const budgetRow = document.createElement("tr");
    const cells = [
      COMPONENT_LABELS[item.component],
      formatNumber(item.uncertainty),
      formatNumber(item.sensitivity),
      formatNumber(item.contribution),
      item.fraction === null ? "—" : `${Number((item.fraction * 100).toFixed(2))}%`,
    ];
    cells.forEach((text, index) => {
      const cell = document.createElement("td");
      cell.textContent = text;
      if (index >= 3 && item.contribution < 0) cell.className = "negative-number";
      budgetRow.append(cell);
    });
    elements.budgetRows.append(budgetRow);
  });
}

function showToast(message, kind = "success") {
  const toast = document.createElement("div");
  toast.className = `toast ${kind === "error" ? "error" : ""}`;
  toast.textContent = message;
  elements.toastRegion.append(toast);
  window.setTimeout(() => toast.remove(), 3600);
}

function loadExample() {
  if (state.rows.length && !window.confirm("载入示例将替换当前表格中的数据，是否继续？")) return;
  state.rows = exampleRows();
  state.analysis = null;
  state.analyzedSignature = null;
  state.selectedResultId = null;
  elements.concentrationUnit.value = "mg/L";
  elements.responseUnit.value = "Abs";
  elements.plotTitleInput.value = "校准曲线";
  elements.plotTitlePosition.value = "top";
  elements.xAxisLabel.value = "浓度";
  elements.yAxisLabel.value = "响应";
  elements.showUnknownPoints.checked = true;
  clearErrors();
  renderTable();
  renderAnalysis();
  runAnalysis({ navigate: false });
}

function parseCsv(text) {
  const rows = [];
  let row = [];
  let field = "";
  let quoted = false;
  const source = text.replace(/^\uFEFF/, "");
  for (let index = 0; index < source.length; index += 1) {
    const char = source[index];
    if (quoted) {
      if (char === '"' && source[index + 1] === '"') {
        field += '"';
        index += 1;
      } else if (char === '"') {
        quoted = false;
      } else {
        field += char;
      }
    } else if (char === '"' && field === "") {
      quoted = true;
    } else if (char === ",") {
      row.push(field);
      field = "";
    } else if (char === "\n" || char === "\r") {
      if (char === "\r" && source[index + 1] === "\n") index += 1;
      row.push(field);
      if (row.some((value) => value.trim() !== "")) rows.push(row);
      row = [];
      field = "";
    } else {
      field += char;
    }
  }
  if (quoted) throw new Error("CSV 中存在未闭合的引号。");
  row.push(field);
  if (row.some((value) => value.trim() !== "")) rows.push(row);
  if (rows.length < 2) throw new Error("CSV 需要包含表头和至少一条测量记录。");
  const headers = rows[0].map((header) => header.trim());
  const required = ["sample_id", "sample_type", "concentration", "response"];
  const missing = required.filter((header) => !headers.includes(header));
  if (missing.length) throw new Error(`CSV 缺少字段：${missing.join(", ")}`);
  if (rows.length - 1 > 2000) throw new Error("最多支持 2000 条测量记录。");
  return rows.slice(1).map((values, index) => {
    if (values.length > headers.length) throw new Error(`CSV 第 ${index + 2} 行的列数超过表头。`);
    const record = Object.fromEntries(headers.map((header, column) => [header, values[column] ?? ""]));
    return {
      id: nextRowId++,
      sampleId: record.sample_id.trim(),
      sampleType: record.sample_type.trim(),
      concentration: record.concentration.trim(),
      response: record.response.trim(),
    };
  });
}

async function importCsv(file) {
  if (!file) return;
  if (state.rows.length && !window.confirm("导入 CSV 将替换当前表格中的数据，是否继续？")) return;
  try {
    const importedRows = parseCsv(await file.text());
    state.rows = importedRows;
    state.analysis = null;
    state.analyzedSignature = null;
    state.selectedResultId = null;
    clearErrors();
    renderTable();
    renderAnalysis();
    switchView("data");
    showToast(`已导入 ${importedRows.length} 条测量记录。`);
    runAnalysis({ navigate: false });
  } catch (error) {
    showToast(error.message, "error");
    setStatus("error", `CSV 导入失败：${error.message}`);
  } finally {
    elements.csvInput.value = "";
  }
}

function openExportModal() {
  if (!document.getElementById("chemistryModal").hidden) return;
  state.previousFocus = document.activeElement;
  configureExportModal();
  elements.exportModal.hidden = false;
  document.getElementById("downloadExportButton").focus();
}

function closeExportModal() {
  elements.exportModal.hidden = true;
  state.previousFocus?.focus();
}

async function exportWorkbook() {
  if (state.exporting) return;
  state.exporting = true;
  const downloadButton = document.getElementById("downloadExportButton");
  downloadButton.disabled = true;
  downloadButton.textContent = "正在生成…";
  refreshState();
  let downloaded = false;
  try {
    const repeat = state.analysisKind === "repeat";
    const response = await postToBackend("/api/export", repeat ? repetitionPayload() : analysisPayload());
    if (!response.ok) throw await backendError(response);
    const blob = await response.blob();
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = state.analysisKind === "repeat" ? "repetition_analysis.xlsx" : "analysis.xlsx";
    document.body.append(anchor);
    anchor.click();
    anchor.remove();
    window.setTimeout(() => URL.revokeObjectURL(url), 0);
    downloaded = true;
  } catch (error) {
    showToast(`导出失败：${error.message}`, "error");
  } finally {
    state.exporting = false;
    downloadButton.disabled = false;
    downloadButton.textContent = "下载 XLSX";
    refreshState();
  }
  if (downloaded) {
    closeExportModal();
    showToast("XLSX 工作簿已生成，已开始下载。");
  }
}

document.querySelectorAll("[data-view]").forEach((tab) => {
  tab.addEventListener("click", () => switchView(tab.dataset.view));
  tab.addEventListener("keydown", (event) => {
    if (!["ArrowLeft", "ArrowRight", "Home", "End"].includes(event.key)) return;
    event.preventDefault();
    const tabs = [...document.querySelectorAll("[data-view]")];
    const current = tabs.indexOf(tab);
    const next = event.key === "Home" ? 0 : event.key === "End" ? tabs.length - 1 : event.key === "ArrowRight" ? (current + 1) % tabs.length : (current - 1 + tabs.length) % tabs.length;
    switchView(tabs[next].dataset.view, true);
  });
});

document.querySelectorAll(".mode-option").forEach((button) => {
  button.addEventListener("click", () => {
    state.mode = button.dataset.mode;
    document.querySelectorAll(".mode-option").forEach((option) => {
      const active = option === button;
      option.classList.toggle("active", active);
      option.setAttribute("aria-pressed", String(active));
    });
    const local = state.mode === "local";
    document.getElementById("environmentBadge").textContent = local ? "本地 · Python 后端" : "网页 · 界面预览";
    document.getElementById("sessionTitle").textContent = local ? "本地分析会话" : "网页分析会话";
    document.getElementById("sessionDescription").textContent = local ? "计算由本机 Python 后端完成，工作簿保存到本地下载位置。" : "当前为网页版界面预览，请求仍发送到本地 Python 服务。";
    renderMetadata();
    showToast(local ? "已切换为本地版界面。" : "已切换为网页版界面预览；当前仍使用本地后端。");
  });
});

elements.tbody.addEventListener("input", (event) => {
  const input = event.target.closest("[data-field]");
  if (!input) return;
  const row = state.rows.find((item) => item.id === Number(input.dataset.rowId));
  if (!row) return;
  row[input.dataset.field] = input.value;
  input.classList.remove("invalid");
  input.removeAttribute("aria-invalid");
  input.removeAttribute("title");
  const tableRow = input.closest("tr");
  if (!tableRow.querySelector(".invalid")) {
    tableRow.classList.remove("row-invalid");
    const status = tableRow.querySelector(".row-status");
    status.className = "row-status";
    status.textContent = "待分析";
  }
  markDirty();
});

elements.tbody.addEventListener("change", (event) => {
  const select = event.target.closest('select[data-field="sampleType"]');
  if (!select) return;
  const row = state.rows.find((item) => item.id === Number(select.dataset.rowId));
  if (!row) return;
  row.sampleType = select.value;
  const concentration = select.closest("tr").querySelector('[data-field="concentration"]');
  concentration.placeholder = row.sampleType === "unknown" ? "未知样品留空" : "标准浓度";
  markDirty();
});

elements.tbody.addEventListener("click", (event) => {
  const button = event.target.closest('[data-action="delete-row"]');
  if (!button) return;
  state.rows = state.rows.filter((row) => row.id !== Number(button.dataset.rowId));
  if (!state.rows.length) {
    state.analysis = null;
    state.analyzedSignature = null;
    renderAnalysis();
  }
  renderTable();
  markDirty();
});

elements.errorSummaryList.addEventListener("click", (event) => {
  const button = event.target.closest("[data-error-row]");
  if (!button) return;
  const input = elements.tbody.querySelector(`[data-row-id="${button.dataset.errorRow}"][data-field="${button.dataset.errorField}"]`);
  input?.focus();
  input?.scrollIntoView({ behavior: "smooth", block: "center" });
});

elements.resultRows.addEventListener("click", (event) => {
  const row = event.target.closest("[data-result-id]");
  if (row) selectResult(row.dataset.resultId);
});

elements.resultRows.addEventListener("keydown", (event) => {
  if (!["Enter", " "].includes(event.key)) return;
  const row = event.target.closest("[data-result-id]");
  if (row) {
    event.preventDefault();
    selectResult(row.dataset.resultId);
  }
});

elements.sampleSelect.addEventListener("change", () => selectResult(elements.sampleSelect.value));
document.getElementById("addRowButton").addEventListener("click", () => {
  const row = { id: nextRowId++, sampleId: "", sampleType: "unknown", concentration: "", response: "" };
  state.rows.push(row);
  renderTable();
  markDirty();
  elements.tbody.querySelector(`[data-row-id="${row.id}"][data-field="sampleId"]`)?.focus();
});
document.getElementById("loadExampleButton").addEventListener("click", loadExample);
document.querySelector('[data-action="load-example"]').addEventListener("click", loadExample);
document.getElementById("clearDataButton").addEventListener("click", () => {
  if (state.rows.length && !window.confirm("确定清空当前测量记录吗？")) return;
  state.rows = [];
  state.analysis = null;
  state.analyzedSignature = null;
  clearErrors();
  renderTable();
  renderAnalysis();
  refreshState();
});
document.getElementById("importButton").addEventListener("click", () => elements.csvInput.click());
elements.csvInput.addEventListener("change", () => importCsv(elements.csvInput.files[0]));
elements.runButton.addEventListener("click", () => runAnalysis());
document.querySelectorAll(".run-analysis-shortcut").forEach((button) => button.addEventListener("click", () => runAnalysis()));
elements.exportButton.addEventListener("click", openExportModal);
document.getElementById("downloadExportButton").addEventListener("click", exportWorkbook);
document.getElementById("closeExportIcon").addEventListener("click", closeExportModal);
elements.exportModal.addEventListener("click", (event) => {
  if (event.target === elements.exportModal) closeExportModal();
});
[
  elements.plotTitleInput,
  elements.plotTitlePosition,
  elements.xAxisLabel,
  elements.concentrationUnit,
  elements.yAxisLabel,
  elements.responseUnit,
  elements.showUnknownPoints,
].forEach((input) => {
  const eventName = input.tagName === "SELECT" || input.type === "checkbox" ? "change" : "input";
  input.addEventListener(eventName, renderCalibration);
});

document.addEventListener("keydown", (event) => {
  const chemistryModal = document.getElementById("chemistryModal");
  const activeModal = !chemistryModal.hidden ? chemistryModal : !elements.exportModal.hidden ? elements.exportModal : null;
  if (event.key === "Escape" && activeModal) {
    if (activeModal === chemistryModal) closeFormulaBuilder();
    else closeExportModal();
    return;
  }
  if (event.ctrlKey && event.key === "Enter" && !activeModal) {
    event.preventDefault();
    runAnalysis();
  }
  if (event.key === "Tab" && activeModal) {
    const focusable = [...activeModal.querySelectorAll("button, [href], input, select, [tabindex]:not([tabindex='-1'])")].filter((node) => !node.disabled && node.getClientRects().length);
    const first = focusable[0];
    const last = focusable[focusable.length - 1];
    if (event.shiftKey && document.activeElement === first) {
      event.preventDefault();
      last.focus();
    } else if (!event.shiftKey && document.activeElement === last) {
      event.preventDefault();
      first.focus();
    }
  }
});

renderTable();
renderAnalysis();
initializeChemistry();
initializeRepetition();
refreshState();
runAnalysis({ navigate: false });
