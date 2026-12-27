// Neighbor sets of vertices 0 to N - 1, or an error message if the submission
// is not a simple graph. Keep in sync with `parse_neighbours` in `score.py`.
function parseNeighbors(submission: JSON, N: number): Set<number>[] | string {
  if (submission === null || typeof submission !== "object"
      || Array.isArray(submission)) {
    return "The JSON file must be an adjacency list!";
  }
  const graph = submission as unknown as Record<string, unknown>;
  const neighbors: Set<number>[] = [];
  for (let i = 0; i < N; i++) {
    const adjacent = graph[i];
    if (adjacent === undefined) {
      return `Vertex ${i} is missing!`;
    }
    if (!Array.isArray(adjacent)) {
      return `The neighbors of vertex ${i} must be a list!`;
    }
    for (const v of adjacent) {
      if (!Number.isInteger(v) || v < 0 || v >= N) {
        return `The neighbors of vertex ${i} must be numbers from 0 to ${N - 1}!`;
      }
      if (v === i) {
        return `Vertex ${i} cannot neighbor itself!`;
      }
    }
    neighbors.push(new Set(adjacent));
  }
  if (Object.keys(graph).length !== N) {
    return `Only the vertices 0 to ${N - 1} are allowed as keys!`;
  }
  for (let i = 0; i < N; i++) {
    for (const v of neighbors[i]) {
      if (!neighbors[v].has(i)) {
        return `Vertex ${i} lists ${v} as a neighbor, but not the other way around!`;
      }
    }
  }
  return neighbors;
}

async function conway_score(submission: JSON, N: number) {
  try {
    const neighbors = parseNeighbors(submission, N);
    if (typeof neighbors === "string") {
      return neighbors;
    }
    let score = 0;
    for (let i = 0; i < N; i++) {
      for (let j = i + 1; j < N; j++) {
        const c = neighbors[i].intersection(neighbors[j]).size;
        const e = +neighbors[j].has(i);
        score += (c - (2 - e)) ** 2;
      }
    }
    return score;
  } catch (e) {
    console.error(e);
    return "Could not score JSON file!";
  }
}

export async function score(submission: JSON) {
  return await conway_score(submission, 99);
}

export async function score6273(submission: JSON) {
  return await conway_score(submission, 6273);
}

export async function score494019(submission: JSON) {
  return await conway_score(submission, 494019);
}

