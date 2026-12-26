/* The addresses of the screens, each under the doctor's personal link. */
export class DemoPaths {
	static home(token: string): string {
		return `/d/${token}`;
	}

	static welcome(token: string): string {
		return `/d/${token}/welcome`;
	}

	static patient(token: string, rowId: number): string {
		return `/d/${token}/case/${rowId}`;
	}

	static journey(token: string, sessionId: string): string {
		return `/d/${token}/session/${sessionId}`;
	}

	static rating(token: string, sessionId: string): string {
		return `/d/${token}/session/${sessionId}/rate`;
	}
}
