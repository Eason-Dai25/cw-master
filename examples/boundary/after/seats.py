"""Check the number of seats requested in one booking."""
import sys


def main():
    try:
        seats = int(sys.stdin.readline())
    except ValueError:
        print("INVALID", file=sys.stderr)
        return 1

    if 1 <= seats <= 8:
        print("BOOKED")
        return 0

    print("OUT_OF_RANGE", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
