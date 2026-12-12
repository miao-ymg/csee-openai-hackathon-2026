const money = '\\$[\\d,]+\\.\\d{2}';
const policy = '[A-Z]{2,6}-\\d{4,}';
const statementRow = new RegExp(`^(${policy})\\s+(.+?)\\s+(${money})\\s+(\\d+(?:\\.\\d+)?%)\\s+(${money})$`);
const inlineRow = new RegExp(`^(${policy})\\s*\\|\\s*(.+?)\\s*\\|\\s*(${money})$`);
const totalRow = new RegExp(`^TOTAL\\s+(?:${money}\\s+)?(${money})$`, 'i');

const cents = amount => Number(amount.replace(/[$,.]/g, ''));

function readCommission(lines) {
  const rows = [];
  const evidence = [];
  let header;
  let total;
  for (const [index, entry] of lines.entries()) {
    for (const raw of entry.text.split('\n')) {
      const line = raw.trim();
      if (/\bpolic\w*\b.*\bcomm?ission\b/i.test(line)) header = index;
      const full = statementRow.exec(line);
      const inline = inlineRow.exec(line);
      if (full || inline) {
        rows.push(full ? full.slice(1) : [inline[1], inline[2], '', '', inline[3]]);
        evidence.push(index);
      } else if (line.match(new RegExp(`^${policy}\\s`))) {
        return null;
      }
      const reported = totalRow.exec(line);
      if (reported) {
        total = reported[1];
        evidence.push(index);
      }
    }
  }
  if (header === undefined || rows.length < 2 || !total || new Set(rows.map(row => row[0])).size !== rows.length
      || cents(total) !== rows.reduce((sum, row) => sum + cents(row[4]), 0)) return null;
  return { rows, total, evidence: [...new Set([header, ...evidence])].map(index => lines[index]) };
}

function sameSheet(actual, expected) {
  return Array.isArray(actual) && actual.length === expected.length
    && expected.every((row, i) => Array.isArray(actual[i]) && row.length === actual[i].length
      && row.every((value, j) => value === actual[i][j]));
}

module.exports = { readCommission, sameSheet };
