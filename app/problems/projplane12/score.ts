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

const ORDER = 12;
const P = ORDER * ORDER + ORDER + 1;
const K = ORDER + 1;

export async function score(nums: Decimal[]): Promise<bigint | string> {
  try {
    const v = toInts(nums);
    if (typeof v === "string") return v;
    if (v.length !== P * K) return `Must submit exactly ${P * K} numbers!`;
    for (const x of v) if (x < 0 || x >= P) return `Every entry must be between 0 and ${P - 1}!`;
    const lam = new Int32Array(P * P);
    for (let l = 0; l < P; l++) {
      const line = v.slice(l * K, (l + 1) * K);
      if (new Set(line).size !== K) return `Line ${l + 1} repeats a point!`;
      for (let a = 0; a < K; a++)
        for (let b = a + 1; b < K; b++) {
          const p = Math.min(line[a], line[b]);
          const q = Math.max(line[a], line[b]);
          lam[p * P + q]++;
        }
    }
    let total = 0;
    for (let p = 0; p < P; p++)
      for (let q = p + 1; q < P; q++) {
        const d = lam[p * P + q] - 1;
        total += d * d;
      }
    return BigInt(total);
  } catch (e) {
    console.error(e);
    return "Could not score CSV file!";
  }
}
