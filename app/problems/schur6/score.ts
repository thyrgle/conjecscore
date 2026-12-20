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

const COLOURS = 6;

export async function score(nums: Decimal[]): Promise<bigint | string> {
  try {
    const c = toInts(nums);
    if (typeof c === "string") return c;
    const n = c.length;
    if (n === 0) return "Empty submission!";
    for (const x of c) if (x < 0 || x >= COLOURS) return `Colours must be between 0 and ${COLOURS - 1}!`;
    for (let x = 1; x <= n; x++) {
      for (let y = x; x + y <= n; y++) {
        if (c[x - 1] === c[y - 1] && c[y - 1] === c[x + y - 1]) return `${x} + ${y} = ${x + y} is monochromatic!`;
      }
    }
    return BigInt(n);
  } catch (e) {
    console.error(e);
    return "Could not score CSV file!";
  }
}
