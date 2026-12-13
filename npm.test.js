'use strict';

const assert = require('assert');
const path = require('path');
const { spawnSync } = require('child_process');

const cli = path.join(__dirname, 'index.js');

const validate = spawnSync(process.execPath, [cli, '--validate'], { encoding: 'utf8' });
assert.strictEqual(validate.status, 0, validate.stderr);

const unsupported = spawnSync(process.execPath, [cli, '--bogus'], { encoding: 'utf8' });
assert.strictEqual(unsupported.status, 2, 'an unsupported flag must exit 2');
assert.match(unsupported.stderr, /unsupported flag/);

const skill = require('./index.js');
assert.strictEqual(skill.loadSkill().valid, true);

assert.throws(
  () => skill.parseFrontMatter('---\nname: a\nname: b\n---\nbody\n'),
  /duplicate front matter key: 'name'/,
);

const missingName = skill.validateSkill(`---\ndescription: d\n---\n${'line\n'.repeat(25)}`);
assert.ok(
  missingName.problems.includes('front matter `name` must be `quantum-reasoning`'),
  'a missing name must report the must-be problem, like the Python CLI',
);

// Trailing newline must not invent a 20th body line (Python splitlines parity).
const nineteen = skill.validateSkill(
  `---\nname: quantum-reasoning\ndescription: d\n---\n${'line\n'.repeat(19)}`,
);
assert.strictEqual(nineteen.bodyLines, 19);
assert.strictEqual(nineteen.valid, false);

// Lone-CR documents parse like Python splitlines documents.
const crOnly = skill.validateSkill(
  `---\rname: quantum-reasoning\rdescription: a sufficiently long description\r---\r# Skill\r${'line\r'.repeat(24)}`,
);
assert.strictEqual(crOnly.valid, true, crOnly.problems.join('; '));

// Python strips quote characters sequentially, mismatched pairs included.
const mismatchedQuotes = skill.validateSkill(
  `---\nname: "quantum-reasoning'\ndescription: a sufficiently long description\n---\n# Skill\n${'line\n'.repeat(24)}`,
);
assert.strictEqual(mismatchedQuotes.valid, true, mismatchedQuotes.problems.join('; '));

const placeholder = skill.validateSkill(
  `---\nname: quantum-reasoning\ndescription: a sufficiently long description\n---\n# Skill\nTODO: write this\n${'line\n'.repeat(24)}`,
);
assert.ok(placeholder.problems.includes('SKILL.md body contains placeholder text'));

console.log('npm CLI contract OK');
