import { readFileSync, writeFileSync } from 'node:fs';
import { createHash } from 'node:crypto';
import { validatePdf, createPdfValidator, formatValidationReport } from '@typfolio/dev-tools/validate';

const dir = '/tmp/probes2/pdfs';
const cases = [
  ['a2b_t.pdf',        '2b',  'good: Typst a-2b vs 2b'],
  ['a2b_ua1_t.pdf',    '2b',  'good: combined a-2b,ua-1 vs 2b'],
  ['a2b_ua1_t.pdf',    'ua1', 'good: combined a-2b,ua-1 vs ua1'],
  ['a2a_ua1_t.pdf',    '2a',  'good: combined a-2a,ua-1 vs 2a'],
  ['a2a_ua1_t.pdf',    'ua1', 'good: combined a-2a,ua-1 vs ua1'],
  ['a2u_ua1_t.pdf',    '2u',  'good: combined a-2u,ua-1 vs 2u'],
  ['a2b_untagged.pdf', 'ua1', 'known-bad: a-2b with pdf_tags=false vs ua1'],
  ['plain_t.pdf',      '2b',  'known-bad: no pdf_standards vs 2b'],
  ['plain_t.pdf',      'ua1', 'known-bad: no pdf_standards vs ua1'],
  ['a4.pdf',           '4',   'good: Typst a-4 vs 4'],
];
const out = [];
for (const [file, flavour, note] of cases) {
  const bytes = readFileSync(`${dir}/${file}`);
  const sha = createHash('sha256').update(bytes).digest('hex');
  const t0 = performance.now();
  try {
    const report = await validatePdf(bytes, { flavour });
    const ms = Math.round(performance.now() - t0);
    out.push({ file, flavour, note, sha256: sha, compliant: report.compliant,
      profile: report.profile?.name, profileRules: report.profile?.rules,
      totalAssertions: report.totalAssertions, failedRules: report.failedRules?.length ?? 0,
      logs: report.logs?.length ?? 0, ms });
    console.log(`${file} vs ${flavour}: compliant=${report.compliant} profile=${report.profile?.name} assertions=${report.totalAssertions} failedRules=${report.failedRules?.length ?? 0} logs=${report.logs?.length ?? 0} ${ms}ms`);
    if (!report.compliant && report.failedRules?.length) console.log('   first failed rule:', report.failedRules[0].specification, report.failedRules[0].clause, '|', (report.failedRules[0].message || '').slice(0, 160));
  } catch (e) {
    out.push({ file, flavour, note, sha256: sha, error: String(e).slice(0, 300) });
    console.log(`${file} vs ${flavour}: ERROR ${String(e).slice(0, 300)}`);
  }
}
const validator = await createPdfValidator();
const comb = readFileSync(`${dir}/a2a_ua1_t.pdf`);
const plain = readFileSync(`${dir}/plain_t.pdf`);
try {
  const declared = validator.detectFlavours(comb);
  console.log('detectFlavours(a2a_ua1_t):', JSON.stringify(declared));
  const reports = validator.validateDeclared(comb);
  console.log('validateDeclared(a2a_ua1_t):', reports.map(r => `${r.profile?.name}=${r.compliant}`).join(', '));
  out.push({ file: 'a2a_ua1_t.pdf', declared, declaredReports: reports.map(r => ({ profile: r.profile?.name, compliant: r.compliant })) });
  console.log('detectFlavours(plain_t):', JSON.stringify(validator.detectFlavours(plain)));
} catch (e) { console.log('validator methods error:', String(e)); }
// nondeterminism check: same validation twice, compare stable fields
try {
  const a = await validatePdf(readFileSync(`${dir}/a2b_untagged.pdf`), { flavour: 'ua1' });
  const b = await validatePdf(readFileSync(`${dir}/a2b_untagged.pdf`), { flavour: 'ua1' });
  const stableA = { c: a.compliant, n: a.failedRules.length, t: a.totalAssertions };
  const stableB = { c: b.compliant, n: b.failedRules.length, t: b.totalAssertions };
  const ctxA = JSON.stringify(a.failedRules.map(r => r.checks.map(c => c.context)));
  const ctxB = JSON.stringify(b.failedRules.map(r => r.checks.map(c => c.context)));
  console.log('repeat-stability stable-fields:', JSON.stringify(stableA) === JSON.stringify(stableB) ? 'IDENTICAL' : 'DIFFER');
  console.log('repeat-stability check-contexts:', ctxA === ctxB ? 'IDENTICAL' : 'DIFFER (expected: glyph context numbers vary)');
  out.push({ nondeterminism: { stableFields: JSON.stringify(stableA) === JSON.stringify(stableB), checkContexts: ctxA === ctxB } });
} catch (e) { console.log('repeat check error:', String(e)); }
writeFileSync('/tmp/probes2/wasm-validation-results.json', JSON.stringify(out, null, 1));
console.log('saved', out.length, 'records');
