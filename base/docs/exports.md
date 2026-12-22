# Exports

CSV files are read by programs and by spreadsheets in all our countries, so every export has the same form whoever
downloads it, whatever the language of the browser:

- comma between the fields, dot in decimal numbers, no thousands separator;
- dates as `yyyy-MM-dd`, dates with a time as `yyyy-MM-dd HH:mm`;
- a field holding a comma, a double quote or a line break is put between double quotes, and its double quotes are
  doubled;
- one header line, lines end with `\n`.
