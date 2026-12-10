import Decimal from 'https://esm.sh/decimal.js';
type Decimal = typeof Decimal

function toInts(nums: Decimal[]): number[] | string {
  const out: number[] = [];
  for (const d of nums) {
    const x = d.toNumber();
    if (!Number.isSafeInteger(x)) return "Every entry must be an integer of moderate size!";
    out.push(x);
  }
  return out;
}

const MAX_N = 2000;
const MAX_A = 10 ** 6;

export async function score(nums: Decimal[]): Promise<bigint | string> {
  try {
    const a = toInts(nums);
    if (typeof a === "string") return a;
    const n = a.length;
    if (n === 0 || n > MAX_N) return `Must submit between 1 and ${MAX_N} numbers!`;
    for (const x of a) if (x < 0 || x > MAX_A) return `Entries must be between 0 and ${MAX_A}!`;
    const total = a.reduce((s, x) => s + x, 0);
    if (total === 0) return "Not all entries can be zero!";
    let peak = 0;
    for (let m = 0; m <= 2 * n - 2; m++) {
      let c = 0;
      for (let i = Math.max(0, m - n + 1); i <= Math.min(m, n - 1); i++) c += a[i] * a[m - i];
      if (c > peak) peak = c;
    }
    const s = (2n * BigInt(n) * BigInt(peak) * 10n ** 9n) / (BigInt(total) * BigInt(total));
    const cap = 2n ** 31n - 1n;
    return s < cap ? s : cap;
  } catch (e) {
    console.error(e);
    return "Could not score CSV file!";
  }
}
