ORDER = 12
P = ORDER * ORDER + ORDER + 1
K = ORDER + 1


async def score(nums: list[int]):
    if len(nums) != P * K or any(x < 0 or x >= P for x in nums):
        return None
    lam = [[0] * P for _ in range(P)]
    for line_no in range(P):
        line = nums[line_no * K:(line_no + 1) * K]
        if len(set(line)) != K:
            return None
        for a in range(K):
            for b in range(a + 1, K):
                p, q = line[a], line[b]
                lam[p][q] += 1
                lam[q][p] += 1
    total = 0
    for p in range(P):
        for q in range(p + 1, P):
            total += (lam[p][q] - 1) ** 2
    return total
