DIM = 5
Q = 7


async def score(nums: list[int]):
    if len(nums) == 0 or len(set(nums)) != len(nums):
        return None
    if any(n < 0 or n >= Q ** DIM for n in nums):
        return None

    def digits(n):
        out = []
        for _ in range(DIM):
            out.append(n % Q)
            n //= Q
        return out

    words = [digits(n) for n in nums]
    for i in range(len(words)):
        for j in range(i + 1, len(words)):
            if all((a - b) % Q in (0, 1, Q - 1) for a, b in zip(words[i], words[j])):
                return None
    return len(nums)
