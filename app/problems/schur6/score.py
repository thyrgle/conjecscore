COLOURS = 6


async def score(nums: list[int]):
    n = len(nums)
    if n == 0 or any(c < 0 or c >= COLOURS for c in nums):
        return None
    col = [None] + list(nums)  # col[i] is the colour of i
    for x in range(1, n + 1):
        for y in range(x, n + 1 - x):
            if col[x] == col[y] == col[x + y]:
                return None
    return n
