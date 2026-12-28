/* Whether the welcome has been shown for a personal link in this browser. */
export class WelcomeSeen {
	// (held here too, for a browser that refuses its storage)
	private static readonly held = new Set<string>();

	// the welcome has been shown for this link
	static has(token: string): boolean {
		const key = WelcomeSeen.key(token);
		if (WelcomeSeen.held.has(key)) return true;
		try { return localStorage.getItem(key) !== null; } catch { return false; }
	}

	// the welcome is shown for this link
	static mark(token: string): void {
		const key = WelcomeSeen.key(token);
		WelcomeSeen.held.add(key);
		try { localStorage.setItem(key, 'seen'); } catch { /* the mark lives in this page alone */ }
	}

	// (the first characters of a link tell it from the others, and open nothing)
	private static key(token: string): string {
		return `cdss-demo-welcome-${token.slice(0, 8)}`;
	}
}
