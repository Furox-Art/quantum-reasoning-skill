#!/usr/bin/env node
'use strict';

/**
 * quantum-reasoning-skill
 *
 * A real, executable entry point for the Node/MCP host ecosystem. It reads the
 * skill contract that ships with this package and exposes it programmatically
 * and from the command line.
 *
 * The previous implementation did `require('./SKILL.md')`, which made Node
 * parse Markdown as JavaScript and throw a SyntaxError on every import.
 * SKILL.md is now read as text via fs.readFileSync.
 */

const fs = require('fs');
const path = require('path');

const REQUIRED_FIELDS = ['name', 'description'];

const SKILL_FILE = path.join(__dirname, 'SKILL.md');
const VERSION_FILE = path.join(__dirname, 'VERSION');

/**
 * Parse leading `---` delimited front matter from the skill document.
 * Deliberately dependency-free: the contract only uses `key: value` pairs.
 *
 * @param {string} text
 * @returns {{fields: Record<string,string>, fenceEnd: number}}
 */
function frontMatterError(message) {
  const error = new Error(message);
  error.exitCode = 1;
  return error;
}

function parseFrontMatter(text) {
  const lines = text.split(/\r\n|\r|\n/);
  if (lines.length === 0 || lines[0].trim() !== '---') {
    throw frontMatterError('SKILL.md must start with a `---` front matter fence');
  }
  let fenceEnd = -1;
  for (let i = 1; i < lines.length; i += 1) {
    if (lines[i].trim() === '---') {
      fenceEnd = i;
      break;
    }
  }
  if (fenceEnd === -1) {
    throw frontMatterError('SKILL.md front matter is not closed');
  }
  const fields = Object.create(null);
  for (const line of lines.slice(1, fenceEnd)) {
    const trimmed = line.trim();
    if (trimmed === '' || trimmed.startsWith('#')) continue;
    const idx = trimmed.indexOf(':');
    if (idx === -1) continue;
    const key = trimmed.slice(0, idx).trim();
    let value = trimmed.slice(idx + 1).trim();
    // Mirror Python's sequential .strip('"').strip("'") semantics.
    value = value
      .replace(/^"+/, '')
      .replace(/"+$/, '')
      .replace(/^'+/, '')
      .replace(/'+$/, '');
    if (key in fields) {
      throw frontMatterError(`duplicate front matter key: '${key}'`);
    }
    fields[key] = value;
  }
  return { fields, fenceEnd };
}

/**
 * Read the packaged skill contract from disk.
 *
 * @returns {string}
 */
function readSkillDocument() {
  // Fatal decoding mirrors Python: invalid UTF-8 is a read error (exit 2),
  // never silently replaced and validated as if it were text.
  return new TextDecoder('utf-8', { fatal: true }).decode(fs.readFileSync(SKILL_FILE));
}

/**
 * Read the packaged VERSION file.
 *
 * @returns {string|null} the version, or null when no readable VERSION file
 *   exists (mirrors the Python CLI, which reports a null package version
 *   instead of failing at import time).
 */
function readVersion() {
  try {
    const raw = fs.readFileSync(VERSION_FILE, 'utf8').trim();
    const version = raw.startsWith('v') ? raw.slice(1) : raw;
    return version || null;
  } catch {
    return null;
  }
}

/**
 * Validate the skill contract.
 *
 * @param {string} text
 * @returns {{name: string, description: string, descriptionLength: number,
 *            bodyLines: number, valid: boolean, problems: string[]}}
 */
function validateSkill(text) {
  const { fields, fenceEnd } = parseFrontMatter(text);
  const problems = [];
  for (const field of REQUIRED_FIELDS) {
    if (!fields[field]) {
      problems.push(`front matter must define a non-empty \`${field}\``);
    }
  }
  if (fields.name !== 'quantum-reasoning') {
    problems.push('front matter `name` must be `quantum-reasoning`');
  }
  const allLines = text.split(/\r\n|\r|\n/);
  if (/(?:\r\n|\r|\n)$/.test(text)) allLines.pop();
  const bodyLines = Math.max(0, allLines.length - (fenceEnd + 1));
  if (bodyLines < 20) {
    problems.push(`SKILL.md body is too short (${bodyLines} lines, expected >= 20)`);
  }
  if ((fields.description || '').length < 20) {
    problems.push('front matter `description` is too short (expected >= 20 characters)');
  }
  const body = allLines.slice(fenceEnd + 1);
  if (!body.some((line) => line.trimStart().startsWith('#'))) {
    problems.push('SKILL.md body must contain at least one heading');
  }
  if (body.filter((line) => line.trimStart().startsWith('```')).length % 2) {
    problems.push('SKILL.md body has unbalanced code fences');
  }
  const bodyText = body.join('\n');
  if (/lorem ipsum/i.test(bodyText) || /\b(TODO|FIXME)\b/.test(bodyText)) {
    problems.push('SKILL.md body contains placeholder text');
  }
  return {
    name: fields.name || '',
    description: fields.description || '',
    descriptionLength: (fields.description || '').length,
    bodyLines,
    valid: problems.length === 0,
    problems,
  };
}

/**
 * Load and validate the packaged skill in one call.
 *
 * @returns {object} the parsed skill definition
 */
function loadSkill() {
  const document = readSkillDocument();
  const { fields } = parseFrontMatter(document);
  const report = validateSkill(document);
  return {
    name: report.name,
    description: report.description,
    version: readVersion(),
    document,
    valid: report.valid,
    problems: report.problems,
    metadata: fields,
  };
}

const USAGE = `quantum-reasoning — inspect the packaged skill contract

Usage:
  quantum-reasoning              Print the skill summary
  quantum-reasoning --json       Print the full report as JSON
  quantum-reasoning --validate   Exit non-zero if the contract is invalid
  quantum-reasoning --path       Print the absolute SKILL.md path
  quantum-reasoning --help       Show this message

Exit codes:
  0  success
  1  invalid skill contract (--validate)
  2  SKILL.md could not be read
`;

const KNOWN_FLAGS = new Set(['--json', '--validate', '--path', '--help', '-h']);

function main(argv) {
  const args = argv.slice(2);
  const wantsJson = args.includes('--json');
  const wantsValidate = args.includes('--validate');
  const wantsPath = args.includes('--path');

  if (args.includes('--help') || args.includes('-h')) {
    process.stdout.write(USAGE);
    return 0;
  }

  const unsupported = args.filter((arg) => arg.startsWith('-') && !KNOWN_FLAGS.has(arg));
  if (unsupported.length > 0) {
    process.stderr.write(`error: unsupported flag(s): ${unsupported.join(', ')}\n`);
    return 2;
  }

  let document;
  try {
    document = readSkillDocument();
  } catch (error) {
    process.stderr.write(`error: ${error.message}\n`);
    return 2;
  }
  if (Buffer.byteLength(document, 'utf8') > 1000000) {
    process.stderr.write(`error: ${SKILL_FILE}: SKILL.md exceeds the 1000000 byte limit\n`);
    return 1;
  }
  let report;
  try {
    report = validateSkill(document);
  } catch (error) {
    process.stderr.write(`error: ${error.message}\n`);
    return error.exitCode ?? 2;
  }
  report.version = readVersion();
  report.path = SKILL_FILE;

  if (wantsPath) {
    process.stdout.write(`${SKILL_FILE}\n`);
    return 0;
  }
  if (wantsJson) {
    process.stdout.write(`${JSON.stringify(report, null, 2)}\n`);
  } else {
    process.stdout.write(`skill:   ${report.name || '<missing name>'}\n`);
    process.stdout.write(`status:  ${report.valid ? 'valid' : 'INVALID'}\n`);
    process.stdout.write(`file:    ${SKILL_FILE}\n`);
    process.stdout.write(`version: ${report.version}\n`);
    process.stdout.write(`body:    ${report.bodyLines} lines\n`);
    for (const problem of report.problems) {
      process.stdout.write(`  - ${problem}\n`);
    }
  }
  if (wantsValidate && !report.valid) {
    return 1;
  }
  return 0;
}

module.exports = {
  name: 'quantum-reasoning-skill',
  version: readVersion(),
  skillFile: SKILL_FILE,
  parseFrontMatter,
  readSkillDocument,
  readVersion,
  validateSkill,
  loadSkill,
};

if (require.main === module) {
  process.exitCode = main(process.argv);
}