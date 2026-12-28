/* A long section text folded to its first words, its line breaks kept, until the doctor opens it in full. */
export class TextFold {
	// a text of more words than this is folded
	static readonly limit = 120;
	// the words a folded text shows
	static readonly shown = 80;

	static words(text: string): number {
		return text.match(/\S+/g)?.length ?? 0;
	}

	static folds(text: string): boolean {
		return TextFold.words(text) > TextFold.limit;
	}

	// the text up to the end of its first shown words, then an ellipsis
	static preview(text: string): string {
		const word = /\S+/g;
		let end = 0;
		for (let count = 0; count < TextFold.shown; count++) {
			const found = word.exec(text);
			if (found === null) break;
			end = found.index + found[0].length;
		}
		return `${text.slice(0, end)} …`;
	}
}
