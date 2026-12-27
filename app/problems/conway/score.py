import asyncio


def parse_neighbours(graph, n):
    """Neighbour sets of vertices 0 to n - 1, or None if not a simple graph."""
    if not isinstance(graph, dict) or graph.keys() != set(map(str, range(n))):
        return None
    neighbours = []
    for i in range(n):
        adjacent = graph[str(i)]
        if not isinstance(adjacent, list) or not all(
            type(v) is int and 0 <= v < n and v != i for v in adjacent
        ):
            return None
        neighbours.append(set(adjacent))
    # Every edge must be listed at both ends.
    if any(i not in neighbours[v] for i in range(n) for v in neighbours[i]):
        return None
    return neighbours


def conway_score(graph, n):
    neighbours = parse_neighbours(graph, n)
    if neighbours is None:
        return None
    # Neighbourhoods as int bitmasks: rebuilding sets for every pair takes
    # minutes for n = 6273.
    masks = [sum(1 << v for v in adjacent) for adjacent in neighbours]
    bad_count = 0
    for i in range(n):
        mask = masks[i]
        for j in range(i+1, n):
            defect = (mask & masks[j]).bit_count() - 2 + (i in neighbours[j])
            bad_count += defect * defect
    return bad_count


async def score(graph):
    return conway_score(graph, 99)


async def score6273(graph):
    # Takes most of a minute, so keep it off the event loop.
    return await asyncio.to_thread(conway_score, graph, 6273)
