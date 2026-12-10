package demo.text;

public final class TextTools {
    // Contract: non-null input; collapse only ordinary ASCII spaces, preserving one
    // leading/trailing space. Tabs and newlines remain unchanged.
    public static String collapseSpaces(String text) {
        return text.replaceAll(" +", " ");
    }

    // Reverse UTF-16 content using StringBuilder's documented surrogate handling.
    public static String reverse(String text) {
        return new StringBuilder(text).reverse().toString();
    }

    public static boolean isPalindrome(String text) {
        return text.equals(new StringBuilder(text).reverse().toString());
    }

    // Empty/whitespace-only strings have zero words; Java regex whitespace separates words.
    public static int countWords(String text) {
        String trimmed = text.trim();
        return trimmed.isEmpty() ? 0 : trimmed.split("\\s+").length;
    }

    public static int countCharacters(String text) {
        return text.length();
    }
}

