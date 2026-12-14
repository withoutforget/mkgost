def double(x: int) -> int:
    return x * 2


values = [2, 3, 5]
result = [double(value) for value in values]
print(result)
