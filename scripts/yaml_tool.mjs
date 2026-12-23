#!/usr/bin/env node
/**
 * Format and lint program.yaml and courses/*.yaml files against JSON Schemas.
 * Uses js-yaml with default dump options to match Release Please's yaml updater.
 *
 * Usage:
 *   node scripts/yaml_tool.mjs format   # Format YAML files in place
 *   node scripts/yaml_tool.mjs check    # Verify formatting and JSON Schema compliance
 */

import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

import Ajv2020 from "ajv/dist/2020.js";
import yaml from "js-yaml";

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const SCHEMAS_DIR = path.join(ROOT, "schemas");

function findProgramFiles(dir) {
  const results = [];
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    if (entry.name === ".git" || entry.name === "node_modules") continue;
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) {
      results.push(...findProgramFiles(full));
    } else if (entry.isFile() && entry.name === "program.yaml") {
      results.push(full);
    }
  }
  return results.sort();
}

function discoverFiles(root) {
  const programs = findProgramFiles(root);
  const courses = [];
  for (const pf of programs) {
    const coursesDir = path.join(path.dirname(pf), "courses");
    if (!fs.statSync(coursesDir, { throwIfNoEntry: false })?.isDirectory()) {
      continue;
    }
    const entries = fs
      .readdirSync(coursesDir)
      .filter((name) => name.endsWith(".yaml"))
      .sort()
      .map((name) => path.join(coursesDir, name));
    courses.push(...entries);
  }
  return { programs, courses };
}

function createAjv() {
  const ajv = new Ajv2020({ allErrors: true });
  ajv.addFormat("uri", (value) => {
    try {
      const parsed = new URL(value);
      return Boolean(parsed.protocol && parsed.host);
    } catch {
      return false;
    }
  });
  return ajv;
}

function loadValidator(ajv, schemaName) {
  const schemaPath = path.join(SCHEMAS_DIR, schemaName);
  const schema = JSON.parse(fs.readFileSync(schemaPath, "utf8"));
  return ajv.compile(schema);
}

function validateSchema(rel, data, validate) {
  if (validate(data)) return [];
  return (validate.errors ?? [])
    .slice()
    .sort((a, b) => a.instancePath.localeCompare(b.instancePath))
    .map((err) => {
      const loc = err.instancePath || "<root>";
      return `${rel} [${loc}]: ${err.message}`;
    });
}

function checkFormatting(rel, data, raw) {
  const expected = yaml.dump(data);
  if (expected === raw) return true;
  console.log(`Format mismatch: ${rel} (run: npm run yaml:format)`);
  return false;
}

function checkFile(filePath, root, validate) {
  const rel = path.relative(root, filePath);
  const raw = fs.readFileSync(filePath, "utf8");
  let data;
  try {
    data = yaml.load(raw);
  } catch (err) {
    return { schemaErrors: [`${rel}: invalid YAML: ${err.message}`], isFormatted: null };
  }

  const schemaErrors = validateSchema(rel, data, validate);
  const isFormatted = checkFormatting(rel, data, raw);
  return { schemaErrors, isFormatted };
}

function cmdFormat(root) {
  const { programs, courses } = discoverFiles(root);
  const targets = [...programs, ...courses];
  if (targets.length === 0) {
    console.error("No program.yaml or course YAML files found.");
    return 1;
  }

  let changed = 0;
  for (const filePath of targets) {
    const raw = fs.readFileSync(filePath, "utf8");
    const data = yaml.load(raw);
    const formatted = yaml.dump(data);
    if (formatted !== raw) {
      fs.writeFileSync(filePath, formatted, "utf8");
      console.log(`Formatted ${path.relative(root, filePath)}`);
      changed += 1;
    }
  }

  console.log(`Done. ${changed}/${targets.length} file(s) updated.`);
  return 0;
}

function cmdCheck(root) {
  const { programs, courses } = discoverFiles(root);
  if (programs.length === 0) {
    console.error("Error: No program.yaml files found.");
    return 1;
  }

  const ajv = createAjv();
  const programValidator = loadValidator(ajv, "program.schema.json");
  const courseValidator = loadValidator(ajv, "course.schema.json");

  const targets = [
    ...programs.map((filePath) => ({ filePath, validate: programValidator })),
    ...courses.map((filePath) => ({ filePath, validate: courseValidator })),
  ];

  const errors = [];
  let formatIssues = 0;

  for (const { filePath, validate } of targets) {
    const { schemaErrors, isFormatted } = checkFile(filePath, root, validate);
    errors.push(...schemaErrors);
    if (isFormatted === false) {
      formatIssues += 1;
    }
  }

  if (formatIssues > 0) {
    errors.push(
      `${formatIssues} file(s) are not formatted. Run: npm run yaml:format`
    );
  }

  if (errors.length > 0) {
    for (const err of errors) {
      console.error(`ERROR: ${err}`);
    }
    return 1;
  }

  console.log(
    `OK: ${programs.length} program(s) and ${courses.length} course(s) passed formatting and schema validation.`
  );
  return 0;
}

const command = process.argv[2];
if (command === "format") {
  process.exit(cmdFormat(ROOT));
} else if (command === "check") {
  process.exit(cmdCheck(ROOT));
} else {
  console.error("Usage: node scripts/yaml_tool.mjs <format|check>");
  process.exit(2);
}
