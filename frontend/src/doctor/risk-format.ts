/* A predicted risk as the screens show it. */
export class RiskFormat {
	// the first target's probability as a whole percentage, such as 47%
	static percent(probs: number[]): string {
		return `${Math.round((probs[0] ?? 0) * 100)}%`;
	}
}
