import {Decimal} from 'https://esm.sh/decimal.js';
type Decimal = typeof Decimal
Decimal.set({
  precision: 1000,
  toExpPos: 9e15
});

// Parsers for submissions. A string result is an error message for the user.
export type Input = JSON | Decimal[] | Decimal | bigint | number[];
export type Parser = (contents: string) => Input;

export function safeJSONParse(json_string: string): Input {
  try {
    return JSON.parse(json_string);
  } catch (e) { // Invalid JSON file!
    console.log(e);
    return "Error parsing JSON file!";
  }
}

export function safeCSVParse(csv_string: string): Input {
  try {
    // Values may be separated by commas, whitespace or newlines, and may end
    // with a comma. An empty value ("1,,2") is still an error.
    const csv_list = csv_string.trim().replace(/,$/, "").split(/\s*,\s*|\s+/);
    const numbers = csv_list.map((num) => new Decimal(num));
    if (!numbers.every((num) => num.isInt())) {
      return "Not every input is an integer!";
    }
    return numbers;
  } catch (e) {
    console.log(e);
    return "Error parsing CSV file!";
  }
}

export function safeNumberParse(num_string: string): Input {
  try {
    return BigInt(num_string);
  } catch (e) {
    console.log(e);
    return "Error parsing number";
  }
}

// Used by problems whose `score.ts` does not export its own `parse`.
export const defaultParsers: Record<string, Parser> = {
  "json": safeJSONParse,
  "csv": safeCSVParse,
  "text": safeNumberParse
}
