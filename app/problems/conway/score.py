import asyncio


def conway_score(graph, n):
    # Neighbourhoods as int bitmasks: rebuilding sets for every pair takes
    # minutes for n = 6273.
    bits = {}
    masks = []
    neighbours = []
    for i in range(n):
        adjacent = set(graph[str(i)])
        neighbours.append(adjacent)
        mask = 0
        for v in adjacent:
            mask |= 1 << bits.setdefault(v, len(bits))
        masks.append(mask)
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
