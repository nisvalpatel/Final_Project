package demo.collections;

import java.util.Arrays;

public final class ArrayTools {
    // Contract: non-null, non-empty array. Does not mutate the array.
    public static int maximum(int[] numbers) {
        return Arrays.stream(numbers).max().getAsInt();
    }

    public static int sum(int[] values) {
        int total = 0;
        for (int value : values) {
            total += value;
        }
        return total;
    }

    public static int[] sortedCopy(int[] values) {
        int[] copy = values.clone();
        Arrays.sort(copy);
        return copy;
    }
}

