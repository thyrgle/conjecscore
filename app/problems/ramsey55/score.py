def count_cliques(adj, k):
    """Count k-cliques in a graph given as a list of neighbour bitmasks."""
    total = 0

    def extend(cand, need):
        nonlocal total
        if need == 1:
            total += cand.bit_count()
            return
        while cand:
            low = cand & -cand
            v = low.bit_length() - 1
            cand ^= low
            nxt = cand & adj[v]
            if nxt.bit_count() >= need - 1:
                extend(nxt, need - 1)

    extend((1 << len(adj)) - 1, k)
    return total


def two_colouring(nums, n):
    """Edge colours in order (0,1), (0,2), ..., (n-2,n-1); returns (colour 1, colour 0)."""
    if len(nums) != n * (n - 1) // 2 or any(b not in (0, 1) for b in nums):
        return None
    one = [0] * n
    zero = [0] * n
    k = 0
    for i in range(n):
        for j in range(i + 1, n):
            target = one if nums[k] == 1 else zero
            target[i] |= 1 << j
            target[j] |= 1 << i
            k += 1
    return one, zero


N = 43


async def score(nums: list[int]):
    graphs = two_colouring(nums, N)
    if graphs is None:
        return None
    one, zero = graphs
    return count_cliques(one, 5) + count_cliques(zero, 5)
