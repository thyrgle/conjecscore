import numpy as np

MAX_N = 2000
MAX_A = 10 ** 6


async def score(nums: list[int]):
    n = len(nums)
    if n == 0 or n > MAX_N or any(a < 0 or a > MAX_A for a in nums):
        return None
    total = sum(nums)
    if total == 0:
        return None
    a = np.array(nums, dtype=np.int64)
    peak = int(np.convolve(a, a).max())
    return min((2 * n * peak * 10 ** 9) // (total * total), 2 ** 31 - 1)
