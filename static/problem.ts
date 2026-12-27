import type {Input, Parser} from './parse.js';

// The server has the same limit, see `MAX_SUBMISSION_LENGTH`.
const MAX_SUBMISSION_LENGTH = 20_000_000;

// Promisfy RileReader, modified from:
// https://thecompetentdev.com/weeklyjstips/tips/65_promisify_filereader/
function read(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(reader.result!.toString());
    reader.onerror = () => reject(reader.error);
    reader.readAsText(file);
  });
}

type Error = string;
type Result = object | number | bigint | string;

const stringify: Record<string, ((txt: (JSON | string)) => string)> = {
  "json": JSON.stringify,
  "csv": (csv) => csv.toString(),
  "text": (text) => text.toString()
}

// A string from a score function means the submission is invalid, unless the
// browser could not score it reliably. The server has the final say on those.
function needsServer(message: string, input: Input): boolean {
  return /^(Could not score|Scoring on server)/.test(message)
    // Score functions round integers this large, so they may wrongly reject.
    || (Array.isArray(input)
        && input.some((num) => !Number.isSafeInteger(Number(num))));
}

class Problem {
  private readonly score: (file: Input) => Promise<Result>;
  private readonly parse: Parser;
  private readonly extension: string;
  private readonly post_url: string;
  private readonly variant: string;

  constructor(score: (file: Input) => Promise<Result>,
              parse: Parser,
              extension: string,
              post_url: string,
              variant: string) {
    this.score = score;
    this.parse = parse;
    this.extension = extension;
    this.post_url = post_url;
    this.variant = variant;
  }

  public async submit(event: any) {
    event.preventDefault();
    const statusDiv = document.getElementById("status");

    const submission: HTMLInputElement | null
    = document.getElementById("submission") as HTMLInputElement;

    // Problems that take numbers in a file also have a box to paste them in.
    const pasted = (document.getElementById("submission-text") as
                    HTMLTextAreaElement | null)?.value ?? "";
    let contents = submission.value;
    if (submission.type === "file") {
      const file = submission.files![0];
      if (file && pasted.trim()) {
        statusDiv!.textContent = "Use either the file or the text box, not both!";
        return;
      }
      if (!file && !pasted.trim()) {
        statusDiv!.textContent
          = `No ${this.extension.toUpperCase()} submitted!`;
        return;
      }
      if (file && file.size > MAX_SUBMISSION_LENGTH) {
        statusDiv!.textContent = "The file is too large! (Limit: 20 MB)";
        return;
      }
      contents = file ? await read(file) : pasted;
    }
    const inputContents: Input | Error = this.parse(contents);
    if (typeof inputContents === "string") { // Problem parsing contents.
      statusDiv!.textContent = inputContents;
    } else {
      const s = await this.score(inputContents);
      if (typeof s === "string") { // Problem scoring contents.
        statusDiv!.textContent = s;
        if (!needsServer(s, inputContents)) return;
      } else {
        statusDiv!.textContent = `You scored ${s}.`;
      }
      // Wait for the save, so the leaderboard reload includes this score.
      const response = await fetch(this.post_url, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          "submission": stringify[this.extension](inputContents),
          "variant": this.variant
        }),
      }).catch(() => null); // No connection.
      if (!response?.ok) {
        const reasons: Record<number, string> = {
          400: " The server rejected this submission, so it was not saved.",
          401: " Log in to save your score."
        };
        statusDiv!.textContent += reasons[response?.status ?? 0]
          ?? " Your score could not be saved.";
      }
    }
  }
}
export {Problem};
