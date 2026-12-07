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

function countCliques(adj: boolean[][], k: number): number {
  let total = 0;
  const extend = (cand: number[], need: number) => {
    if (need === 1) { total += cand.length; return; }
    for (let i = 0; i < cand.length; i++) {
      const v = cand[i];
      const next: number[] = [];
      for (let j = i + 1; j < cand.length; j++) if (adj[v][cand[j]]) next.push(cand[j]);
      if (next.length >= need - 1) extend(next, need - 1);
    }
  };
  extend(Array.from({ length: adj.length }, (_, i) => i), k);
  return total;
}

// Edge colours in order (0,1), (0,2), ..., (n-2,n-1). Returns [colour 1, colour 0].
function twoColouring(bits: number[], n: number): [boolean[][], boolean[][]] | string {
  if (bits.length !== (n * (n - 1)) / 2) return `Must submit exactly ${(n * (n - 1)) / 2} numbers!`;
  const one = Array.from({ length: n }, () => new Array<boolean>(n).fill(false));
  const zero = Array.from({ length: n }, () => new Array<boolean>(n).fill(false));
  let k = 0;
  for (let i = 0; i < n; i++) {
    for (let j = i + 1; j < n; j++) {
      const b = bits[k++];
      if (b !== 0 && b !== 1) return "Every entry must be 0 or 1!";
      const g = b === 1 ? one : zero;
      g[i][j] = g[j][i] = true;
    }
  }
  return [one, zero];
}

const N = 43;

export async function score(nums: Decimal[]): Promise<bigint | string> {
  try {
    const bits = toInts(nums);
    if (typeof bits === "string") return bits;
    const graphs = twoColouring(bits, N);
    if (typeof graphs === "string") return graphs;
    const [one, zero] = graphs;
    return BigInt(countCliques(one, 5) + countCliques(zero, 5));
  } catch (e) {
    console.error(e);
    return "Could not score CSV file!";
  }
}
