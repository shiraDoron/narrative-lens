import fs from "node:fs/promises";
import { FileBlob, SpreadsheetFile } from "@oai/artifact-tool";

function lineCount(text, width) {
  return (text || "").split("\n").reduce((sum, part) => sum + Math.max(1, Math.ceil(part.length / width)), 0);
}

const [input, matrixPath, output, previewDir] = process.argv.slice(2);
const workbook = await SpreadsheetFile.importXlsx(await FileBlob.load(input));
const name = "Preservation_FixedTemplate";
const sheet = workbook.worksheets.getItem(name);
if (previewDir) {
  const blob = await workbook.render({sheetName: name, range: "A1:F3", scale: 1});
  await fs.writeFile(previewDir + "/fixed_before.png", new Uint8Array(await blob.arrayBuffer()));
}
if (matrixPath !== "--preview-only") {
  const rows = JSON.parse(await fs.readFile(matrixPath, "utf8"));
  const existingHeader = sheet.getRange("A1:O1").values[0];
  if (existingHeader[0] !== "Blind Pair ID" || existingHeader[2] !== "Fixed Template Rewrite") {
    throw new Error("Unexpected Fixed Template template");
  }
  sheet.getRange("A2:O2").clear({applyTo: "all"});
  const dimensions = rows.pairs[0].length;
  sheet.getRangeByIndexes(0, 0, rows.pairs.length, dimensions).values = rows.pairs;
  sheet.getRangeByIndexes(0, 0, 1, dimensions).format = {
    fill: "#DDEBF7", font: {bold: true}, wrapText: true, verticalAlignment: "top", rowHeight: 34,
  };
  sheet.getRange("A:A").format.columnWidth = 27;
  sheet.getRange("B:C").format.columnWidth = 60;
  sheet.getRange("P:AC").format.columnWidth = 18;
  sheet.getRange("AC:AC").format.columnWidth = 42;
  sheet.getRangeByIndexes(1, 1, rows.pairs.length - 1, 2).format = {wrapText: true, verticalAlignment: "top"};
  const pairBody = sheet.getRangeByIndexes(1, 0, rows.pairs.length - 1, dimensions);
  pairBody.format.verticalAlignment = "top";
  sheet.getRangeByIndexes(1, 28, rows.pairs.length - 1, 1).format.wrapText = true;
  for (let i = 1; i < rows.pairs.length; i++) {
    const [, original, rewrite] = rows.pairs[i];
    const lines = Math.max(lineCount(original, 66), lineCount(rewrite, 66), lineCount(rows.pairs[i][28], 46));
    sheet.getCell(i, 0).format.rowHeight = Math.min(360, Math.max(70, 15 * lines + 12));
  }
  sheet.freezePanes.freezeRows(1);
  for (let column = 3; column <= 12; column++) {
    sheet.getRangeByIndexes(1, column, rows.pairs.length - 1, 1).dataValidation =
      {rule: {type: "list", values: ["Preserved", "Partially Preserved", "Not Preserved"]}};
  }
  sheet.getRangeByIndexes(1, 13, rows.pairs.length - 1, 1).dataValidation =
    {rule: {type: "list", values: ["High", "Medium", "Low"]}};
  const evidence = workbook.worksheets.add("FixedTemplate_Evidence");
  evidence.getRangeByIndexes(0, 0, rows.evidence.length, rows.evidence[0].length).values = rows.evidence;
  evidence.getRange("A1:J1").format = {fill: "#DDEBF7", font: {bold: true}, wrapText: true, rowHeight: 30};
  evidence.getRange("A:J").format.columnWidth = 18;
  evidence.getRange("D:D").format.columnWidth = 43;
  evidence.getRange("H:H").format.columnWidth = 67;
  evidence.getRangeByIndexes(1, 3, rows.evidence.length - 1, 1).format.wrapText = true;
  evidence.getRangeByIndexes(1, 7, rows.evidence.length - 1, 1).format.wrapText = true;
  evidence.getRangeByIndexes(1, 0, rows.evidence.length - 1, 10).format.verticalAlignment = "top";
  for (let i = 1; i < rows.evidence.length; i++) {
    const lines = Math.max(lineCount(rows.evidence[i][3], 45), lineCount(rows.evidence[i][7], 76));
    evidence.getCell(i, 0).format.rowHeight = Math.min(290, Math.max(30, 15 * lines + 10));
  }
  evidence.freezePanes.freezeRows(1);

  const instructions = workbook.worksheets.getItem("Instructions");
  const prior = instructions.getRange("A1:A30").values;
  const idx = prior.findIndex(([v]) => typeof v === "string" && v.includes("Preservation_FixedTemplate"));
  if (idx >= 0) {
    instructions.getCell(idx, 0).values = [[
      "Preservation_FixedTemplate: Train/Dev only. Human review columns remain editable. AI codes and numeric cues are separate. FixedTemplate_Evidence links field-value candidates to source offsets.",
    ]];
  }
  workbook.recalculate();
  if (previewDir) {
    for (const [tab, range, file] of [[name, "A1:D4", "fixed_after.png"],
         [name, "P1:AD4", "fixed_ai_columns.png"], ["FixedTemplate_Evidence", "A1:J4", "fixed_evidence.png"]]) {
      const blob = await workbook.render({sheetName: tab, range, scale: .85});
      await fs.writeFile(previewDir + "/" + file, new Uint8Array(await blob.arrayBuffer()));
    }
  }
  const xlsx = await SpreadsheetFile.exportXlsx(workbook);
  await xlsx.save(output);
}
