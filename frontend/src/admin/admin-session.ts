/* The admin's sign-in in this browser tab: the admin secret, kept until the tab closes or the admin signs out. */
const key = 'cdss-demo-admin-secret';

export class AdminSession {
	// (held here too, for a browser that refuses the tab's storage)
	private static held: string | null = null;

	// the secret of the signed-in admin, or null when nobody is signed in
	static secret(): string | null {
		if (AdminSession.held !== null) return AdminSession.held;
		try { AdminSession.held = sessionStorage.getItem(key); } catch { /* the secret lives in this page alone */ }
		return AdminSession.held;
	}

	// signed in with this secret
	static open(secret: string): void {
		AdminSession.held = secret;
		try { sessionStorage.setItem(key, secret); } catch { /* the secret lives in this page alone */ }
	}

	// signed out
	static close(): void {
		AdminSession.held = null;
		try { sessionStorage.removeItem(key); } catch { /* nothing was stored */ }
	}
}
