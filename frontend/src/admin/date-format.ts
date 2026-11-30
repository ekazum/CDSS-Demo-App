/* A stored time as the admin's tables show it. */
export class DateFormat {
	// an ISO time as a short date and time in the browser's own place and language
	static short(iso: string): string {
		return new Intl.DateTimeFormat(undefined, { dateStyle: 'medium', timeStyle: 'short' }).format(new Date(iso));
	}
}
