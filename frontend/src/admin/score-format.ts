/* A score as the ratings table shows it. */
export class ScoreFormat {
	// a whole score as it is, any other to one decimal, and a missing one as a dash
	static show(score: number | null | undefined): string {
		if (score === null || score === undefined) return '–';
		return Number.isInteger(score) ? String(score) : score.toFixed(1);
	}
}
