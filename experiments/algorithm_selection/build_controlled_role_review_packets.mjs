/** Create two local, independently randomized blind review packets.
 * Reads only the frozen 29-pair Train pilot. It never writes outside local/.
 * The workbook contains source-derived text; rights are not cleared for sharing.
 */
import fs from "node:fs/promises";
import path from "node:path";
import { SpreadsheetFile, Workbook } from "@oai/artifact-tool";

const repo = process.cwd();
const frozenDir = path.join(repo, "local/frozen/EXP-CONTEXT-ROLE-CONTROLS-PILOT-029-c5323a5");
const outputDir = path.join(frozenDir, "review_packets");
if (!outputDir.startsWith(path.join(repo, "local"))) throw new Error("Output must remain under local/");
const pairs = JSON.parse(await fs.readFile(path.join(frozenDir, "output/private_pairs.json"), "utf8"));
if (pairs.length !== 29) throw new Error("Expected the frozen 29-pair pilot");

const headerColor = "#233B50";
const paleColor = "#E7EEF2";
const fontName = "Helvetica Neue";
const meaningFields = [
  "Narrative relation", "Stance", "Responsibility", "Values", "Claim strength",
  "Attribution", "Causality", "Modality / certainty", "Negation", "Facts / context",
  "Topic", "Other difference / rationale",
];
const roles = ["Evidence", "Signal", "Carrier", "Noise candidate"];

function rngFor(seed) {
  let state = seed >>> 0;
  return () => {
    state = (1664525 * state + 1013904223) >>> 0;
    return state / 0x100000000;
  };
}

function shuffledForReviewer(reviewerIndex) {
  const rand = rngFor(20261214 + reviewerIndex * 7919);
  const items = [...pairs];
  for (let i = items.length - 1; i > 0; i--) {
    const j = Math.floor(rand() * (i + 1));
    [items[i], items[j]] = [items[j], items[i]];
  }
  return items.map((item, i) => {
    const swap = rand() >= 0.5;
    return {
      pairId: `P${String(i + 1).padStart(2, "0")}`,
      sourcePairId: item.pair_id,
      condition: item.condition,
      textA: swap ? item.variant_text : item.source_text,
      textB: swap ? item.source_text : item.variant_text,
    };
  });
}

function title(sheet, heading, tabName, lastCol) {
  sheet.showGridLines = false;
  sheet.getRange("A:A").format.columnWidth = 2;
  sheet.getRange("B2").values = [[heading]];
  sheet.getRange("B2").format.font = { name: fontName, size: 14, bold: true, color: headerColor };
  sheet.getRange(`B2:${lastCol}2`).format.borders = { bottom: { style: "thin", color: "#9FB5C1" } };
  sheet.getRange("B3").values = [[tabName]];
  sheet.getRange("B3").format.font = { name: fontName, size: 10, italic: true, color: "#666666" };
}

function styleHeader(range) {
  range.format = {
    fill: headerColor,
    font: { name: fontName, size: 10, bold: true, color: "#FFFFFF" },
    wrapText: true,
    horizontalAlignment: "center",
    verticalAlignment: "center",
  };
}

async function buildPacket(reviewerIndex) {
  const reviewerLabel = reviewerIndex === 1 ? "Reviewer A" : "Reviewer B";
  const rows = shuffledForReviewer(reviewerIndex);
  const workbook = Workbook.create();
  const instructions = workbook.worksheets.add("Instructions");
  title(instructions, "Independent blind review", "Instructions", "D");
  instructions.getRange("B5:D5").values = [["Purpose", "Review each pair independently", ""]];
  instructions.getRange("B5:D5").format = { fill: paleColor, font: { name: fontName, size: 10, bold: true, color: headerColor } };
  const textRows = [
    ["1", "Compare A and B without guessing which edit was intended. The pair order and A/B direction were randomized."],
    ["2", "Mark each meaning dimension separately. Use Same only when the relevant relation is preserved, Changed when it differs, Unknown when you reviewed it but cannot decide, and Unreviewed when you did not assess it."],
    ["3", "On Evidence spans, identify the exact quoted evidence in each text. Signal and Carrier may overlap. Mark Noise candidate only for a span that appears separable without losing meaning; do not infer noise from absence."],
    ["4", "For Evidence, Signal, Carrier and Noise candidate, use present / absent / unknown / unreviewed. Absent means reviewed and not found. Unknown means reviewed but unclear. Unreviewed means not checked."],
    ["5", "Whenever status is present, paste the exact span. If no span was reviewed, leave the quote blank. Do not treat a blank as absent."],
    ["6", "Distinguish who asserts a proposition, who is responsible for an action, whether the author endorses it, and how certain or forceful it is."],
    ["7", "These source-derived excerpts are restricted to this local packet. Do not circulate or upload them before item-level rights are confirmed."],
  ];
  instructions.getRange(`B6:C${5 + textRows.length}`).values = textRows;
  instructions.getRange(`B6:B${5 + textRows.length}`).format = { font: { name: fontName, size: 10, bold: true, color: headerColor }, verticalAlignment: "top" };
  instructions.getRange(`C6:C${5 + textRows.length}`).format = { font: { name: fontName, size: 10 }, wrapText: true, verticalAlignment: "top" };
  instructions.getRange("B:B").format.columnWidth = 12;
  instructions.getRange("C:C").format.columnWidth = 105;
  instructions.getRange("D:D").format.columnWidth = 4;
  instructions.getRange(`B6:C${5 + textRows.length}`).format.rowHeight = 36;
  instructions.getRange("B14:C14").values = [["Practice", "Invented examples and suggested judgments. Do not use them as a checklist for the scored pairs."]];
  instructions.getRange("B14:C14").format = { fill: paleColor, font: { name: fontName, size: 10, bold: true, color: headerColor }, wrapText: true };
  const examples = [
    ["Style wording", "The fictional committee rejected the plan because the footpath flooded.", "The committee turned down the plan because flooding affected the path.", "Likely Same for stance, actor, attribution, causality and facts; wording/register changed. Check rather than assume."],
    ["Attribution", "A fictional report says the bridge is safe.", "The bridge is safe.", "Changed attribution and certainty source. The proposition is no longer explicitly reported as a report's claim."],
    ["Negation", "The fictional review found that the rule reduced costs.", "The fictional review found that the rule did not reduce costs.", "Changed negation and proposition. Mark the negation and claim relation Changed."],
  ];
  instructions.getRange("B15:E15").values = [["Practice case", "Text A", "Text B", "Suggested discussion"]];
  styleHeader(instructions.getRange("B15:E15"));
  instructions.getRange("B16:E18").values = examples;
  instructions.getRange("B16:E18").format = { font: { name: fontName, size: 10 }, wrapText: true, verticalAlignment: "top" };
  instructions.getRange("B:B").format.columnWidth = 18;
  instructions.getRange("C:C").format.columnWidth = 55;
  instructions.getRange("D:D").format.columnWidth = 55;
  instructions.getRange("E:E").format.columnWidth = 58;
  instructions.getRange("B16:E18").format.rowHeight = 72;

  const meaning = workbook.worksheets.add("Meaning review");
  title(meaning, "Meaning comparison", "Meaning review", "P");
  const meaningHeaders = ["Pair ID", "Text A", "Text B", ...meaningFields];
  meaning.getRangeByIndexes(4, 1, 1, meaningHeaders.length).values = [meaningHeaders];
  styleHeader(meaning.getRangeByIndexes(4, 1, 1, meaningHeaders.length));
  const meaningValues = rows.map((r) => [r.pairId, r.textA, r.textB, ...Array(meaningFields.length).fill(null)]);
  meaning.getRangeByIndexes(5, 1, meaningValues.length, meaningHeaders.length).values = meaningValues;
  meaning.getRange("B:B").format.columnWidth = 12;
  meaning.getRange("C:D").format.columnWidth = 58;
  meaning.getRange("E:O").format.columnWidth = 18;
  meaning.getRange("P:P").format.columnWidth = 40;
  meaning.getRange(`B6:P${5 + rows.length}`).format = { font: { name: fontName, size: 10, color: "#202020" }, wrapText: true, verticalAlignment: "top" };
  meaning.getRange(`C6:D${5 + rows.length}`).format.fill = "#F7F9FA";
  meaning.getRange(`B6:P${5 + rows.length}`).format.rowHeight = 110;
  meaning.freezePanes.freezeRows(5);
  meaning.dataValidations.add({ range: `E6:P${5 + rows.length}`, rule: { type: "list", values: ["Same", "Changed", "Unknown", "Unreviewed"] } });

  const spans = workbook.worksheets.add("Evidence spans");
  title(spans, "Evidence and role spans", "Evidence spans", "U");
  const spanHeaders = ["Pair ID", "Text A", "Text B"];
  for (const role of roles) spanHeaders.push(`${role} A status`, `${role} A exact span`, `${role} B status`, `${role} B exact span`);
  spanHeaders.push("Rationale / uncertainty");
  spans.getRangeByIndexes(4, 1, 1, spanHeaders.length).values = [spanHeaders];
  styleHeader(spans.getRangeByIndexes(4, 1, 1, spanHeaders.length));
  const spanValues = rows.map((r) => [r.pairId, r.textA, r.textB, ...Array(roles.length * 4 + 1).fill(null)]);
  spans.getRangeByIndexes(5, 1, spanValues.length, spanHeaders.length).values = spanValues;
  spans.getRange("B:B").format.columnWidth = 12;
  spans.getRange("C:D").format.columnWidth = 55;
  spans.getRange("E:E").format.columnWidth = 17;
  spans.getRange("F:F").format.columnWidth = 40;
  spans.getRange("G:G").format.columnWidth = 17;
  spans.getRange("H:H").format.columnWidth = 40;
  spans.getRange("I:U").format.columnWidth = 17;
  spans.getRange(`B6:${String.fromCharCode(64 + spanHeaders.length + 1)}${5 + rows.length}`).format = { font: { name: fontName, size: 10, color: "#202020" }, wrapText: true, verticalAlignment: "top" };
  spans.getRange(`C6:D${5 + rows.length}`).format.fill = "#F7F9FA";
  spans.getRange(`B6:${String.fromCharCode(64 + spanHeaders.length + 1)}${5 + rows.length}`).format.rowHeight = 110;
  spans.freezePanes.freezeRows(5);
  for (let statusCol = 5; statusCol <= 5 + (roles.length - 1) * 4 + 2; statusCol += 4) {
    const letter = columnLetter(statusCol);
    const secondLetter = columnLetter(statusCol + 2);
    spans.dataValidations.add({ range: `${letter}6:${letter}${5 + rows.length}`, rule: { type: "list", values: ["present", "absent", "unknown", "unreviewed"] } });
    spans.dataValidations.add({ range: `${secondLetter}6:${secondLetter}${5 + rows.length}`, rule: { type: "list", values: ["present", "absent", "unknown", "unreviewed"] } });
  }

  workbook.worksheets.setActiveWorksheet("Meaning review");
  await fs.mkdir(outputDir, { recursive: true });
  const filename = reviewerIndex === 1 ? "reviewer_A_blind_packet.xlsx" : "reviewer_B_blind_packet.xlsx";
  const xlsx = await SpreadsheetFile.exportXlsx(workbook);
  await xlsx.save(path.join(outputDir, filename));
  const preview = await workbook.render({ sheetName: "Meaning review", range: "B2:O9", scale: 1, format: "png" });
  await fs.writeFile(path.join(outputDir, filename.replace(".xlsx", "_preview.png")), new Uint8Array(await preview.arrayBuffer()));
  return rows.map(({ pairId, sourcePairId, condition }) => ({ reviewer: reviewerLabel, pairId, sourcePairId, condition }));
}

function columnLetter(column) {
  let result = "";
  while (column > 0) {
    const remainder = (column - 1) % 26;
    result = String.fromCharCode(65 + remainder) + result;
    column = Math.floor((column - 1) / 26);
  }
  return result;
}

const keyA = await buildPacket(1);
const keyB = await buildPacket(2);
await fs.writeFile(path.join(outputDir, "reviewer_assignment_key.json"), JSON.stringify({ schema: "controlled-role-blind-packet-key-v1", packets: [...keyA, ...keyB] }, null, 2) + "\n", "utf8");
console.log(JSON.stringify({ outputDir: path.relative(repo, outputDir), reviewerPackets: 2, pairRowsEach: 29, rights: "local only; not cleared for distribution" }));
