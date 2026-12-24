"""Synthetic input for the start command. No device implementation is implied."""


def row_transform(rows):
    result = []
    for row in rows:
        mean = sum(row) / len(row)
        result.append([x - mean for x in row])
    return result
