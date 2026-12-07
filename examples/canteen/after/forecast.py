"""Print the mean absolute error from a list of daily absolute errors."""
import sys


def mean_error(errors):
    return sum(errors) / len(errors)


if __name__ == "__main__":
    print(mean_error([int(x) for x in sys.argv[1:]]))
