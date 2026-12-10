package demo.misc;

public final class FormatTools {
    // Same contract as TextTools.collapseSpaces: non-null; ordinary ASCII spaces
    // only, preserving a single leading/trailing space and all other characters.
    public static String normalizeSpaces(String input) {
        StringBuilder result = new StringBuilder();
        boolean previousSpace = false;
        for (int i = 0; i < input.length(); i++) {
            char current = input.charAt(i);
            if (current != ' ' || !previousSpace) {
                result.append(current);
            }
            previousSpace = current == ' ';
        }
        return result.toString();
    }

    // Contract: min <= max, inclusive bounds.
    public static int bound(int value, int min, int max) {
        return Math.min(max, Math.max(min, value));
    }

    public static String formatInteger(int value) {
        return Integer.toString(value);
    }

    // Near-exact duplicate of NumberTools.square; Java integer overflow is preserved.
    public static int squared(int value) {
        return value * value;
    }
}

