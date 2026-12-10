package demo.math;

public final class NumberTools {
    // Contract: min <= max, inclusive bounds.
    public static int clamp(int value, int min, int max) {
        if (value < min) {
            return min;
        }
        if (value > max) {
            return max;
        }
        return value;
    }

    // Contract: non-null, non-empty array. Does not mutate the array.
    public static int largest(int[] values) {
        int largest = values[0];
        for (int value : values) {
            if (value > largest) {
                largest = value;
            }
        }
        return largest;
    }

    public static int parseInteger(String text) {
        return Integer.parseInt(text);
    }

    public static int square(int number) {
        return number * number;
    }
}

