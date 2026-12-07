"""Print the mean absolute error from a list of daily absolute errors."""
import sys


def mean_error(errors):
    misses = [value for value in errors if value > 0]
    return sum(misses) / len(misses)


if __name__ == "__main__":
    print(mean_error([int(x) for x in sys.argv[1:]]))
