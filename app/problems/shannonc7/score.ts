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

const DIM = 5;
const Q = 7;

export async function score(nums: Decimal[]): Promise<bigint | string> {
  try {
    const v = toInts(nums);
    if (typeof v === "string") return v;
    if (v.length === 0) return "Empty submission!";
    const size = Q ** DIM;
    const seen = new Set<number>();
    for (const x of v) {
      if (x < 0 || x >= size) return `Every entry must be between 0 and ${size - 1}!`;
      if (seen.has(x)) return `Word ${x} appears twice!`;
      seen.add(x);
    }
    const words = v.map((x0) => {
      let x = x0;
      const d: number[] = [];
      for (let k = 0; k < DIM; k++) { d.push(x % Q); x = Math.floor(x / Q); }
      return d;
    });
    for (let i = 0; i < words.length; i++)
      for (let j = i + 1; j < words.length; j++) {
        let confusable = true;
        for (let k = 0; k < DIM; k++) {
          const diff = (words[i][k] - words[j][k] + Q) % Q;
          if (diff !== 0 && diff !== 1 && diff !== Q - 1) { confusable = false; break; }
        }
        if (confusable) return `Words ${v[i]} and ${v[j]} are confusable!`;
      }
    return BigInt(v.length);
  } catch (e) {
    console.error(e);
    return "Could not score CSV file!";
  }
}
